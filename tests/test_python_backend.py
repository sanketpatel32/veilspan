"""The standalone client must never discover or start the Desert Ant CLI."""

import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from veilspan import Label, Redact, RedactionOptions, _presidio, redact_structured
from veilspan.__main__ import main


@pytest.fixture(autouse=True)
def no_runtime(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Unexpected runtime lookup, process or download")

    monkeypatch.setenv("VEILSPAN_CLI", "unused")
    monkeypatch.setattr("veilspan.client._cli_path", forbidden)
    monkeypatch.setattr("veilspan.client.subprocess.Popen", forbidden)
    monkeypatch.setattr("veilspan.client.ThreadPoolExecutor", forbidden)
    monkeypatch.setattr("urllib.request.urlopen", forbidden)


def test_python_batch_matches_structured_and_restores(monkeypatch):
    monkeypatch.setitem(sys.modules, "presidio_analyzer", None)
    monkeypatch.setitem(sys.modules, "spacy", None)
    options = RedactionOptions(profile="finance", include_age_statistics=True)
    text = "🔒 [EMAIL_1] demo@example.org. Mean age: 34. CVV: 123."
    with Redact(backend="python", default_options=options) as client:
        assert client.cli_version is None
        first, blank, second = client.redact_many([text, "  ", text])
        assert first == second == redact_structured(text, options)
        assert (
            first.redacted_text
            == "🔒 [EMAIL_1] [EMAIL_2]. Mean age: [AGE_1]. CVV: [PAYMENT_CODE_1]."
        )
        assert all(
            i.source == "rule" and text[i.start : i.end] == i.original for i in first
        )
        assert first.restore(first.redacted_text) == text
        assert blank.redacted_text == "  "
        first.items.clear()
        assert len(second) == 3
        only_age = RedactionOptions(labels=frozenset({Label.AGE}))
        assert client.redaction(text, only_age).redacted_text == text
    client.close()
    with pytest.raises(RuntimeError, match="closed"):
        client.redaction(text)


def test_python_can_add_and_reuse_english_analyzer(monkeypatch):
    analyzer = Mock()
    analyzer.analyze.return_value = [
        SimpleNamespace(start=0, end=10, entity_type="PERSON", score=0.85)
    ]
    factory = Mock(return_value=analyzer)
    monkeypatch.setattr(_presidio, "create_analyzer", factory)
    text = "Alan Jones wrote to demo@example.org."
    high = RedactionOptions(high_recall=True)
    with Redact(backend="python") as client:
        assert client.redaction(text) == redact_structured(text)
        factory.assert_not_called()
        result = client.redaction(text, high)
        assert result.redacted_text == "[PERSON_1] wrote to [EMAIL_1]."
        assert [i.source for i in result] == ["presidio", "rule"]
        assert result.restore(result.redacted_text) == text
        assert client.redaction(text, high) == result
        factory.assert_called_once_with()
        assert client.redaction(text) == redact_structured(text)


def test_missing_english_analyzer_does_not_silently_drop_requested_checks(monkeypatch):
    monkeypatch.setitem(sys.modules, "presidio_analyzer", None)
    with Redact(backend="python") as client:
        with pytest.raises(RuntimeError, match="high-recall"):
            client.redaction("Hello", RedactionOptions(high_recall=True))
        assert client.redaction("a@example.org").redacted_text == "[EMAIL_1]"


def test_invalid_backend_combinations_fail_before_runtime_lookup():
    with pytest.raises(ValueError, match="backend"):
        Redact(backend="pythn")
    with pytest.raises(ValueError, match="executable"):
        Redact(backend="python", executable="unused")
    with pytest.raises(ValueError, match="from_pretrained"):
        Redact.from_pretrained(backend="python")


def test_python_setup(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["veilspan", "setup", "--backend", "python"])
    main()
    assert "Python rules ready" in capsys.readouterr().out
