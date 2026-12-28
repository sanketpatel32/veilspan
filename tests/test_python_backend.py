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
    monkeypatch.setattr("subprocess.Popen", forbidden)
    monkeypatch.setattr("concurrent.futures.ThreadPoolExecutor", forbidden)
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


@pytest.mark.parametrize(
    "args", [["setup", "--backend", "python"], ["--backend", "python", "setup"]]
)
def test_python_setup(monkeypatch, capsys, args):
    monkeypatch.setattr(sys, "argv", ["veilspan", *args])
    main()
    assert "Python rules ready" in capsys.readouterr().out


@pytest.mark.parametrize("args", [["setup", "--lines"], ["redact", "--high-recall"]])
def test_commands_reject_mixed_options_before_runtime_lookup(monkeypatch, args):
    monkeypatch.setattr(sys, "argv", ["veilspan", *args])
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 2


def test_stream_reads_one_batch_at_a_time_and_isolates_repeats(monkeypatch):
    record = "🔒 [EMAIL_1] user@example.org, Age: 42"
    source = iter([record, record, record, " ", "last"])
    options = RedactionOptions(labels={Label.EMAIL})
    with Redact(backend="python") as client:
        calls = Mock(wraps=client.redaction)
        monkeypatch.setattr(client, "redaction", calls)
        stream = client.iter_redact(source, options, batch_size=2)
        calls.assert_not_called()
        first = next(stream)
        assert first.redacted_text == "🔒 [EMAIL_1] [EMAIL_2], Age: 42"
        first.items.clear()
        assert next(stream).restore(first.redacted_text) == record
        assert calls.call_count == 1
        assert [r.original_text for r in stream] == [record, " ", "last"]
        assert calls.call_count == 4
        assert list(client.iter_redact([])) == []


def test_stream_does_not_consume_next_batch_or_swallow_errors():
    def records():
        yield "one@example.org"
        raise OSError("read failed")

    with Redact(backend="python") as client:
        stream = client.iter_redact(records(), batch_size=1)
        assert next(stream).redacted_text == "[EMAIL_1]"
        with pytest.raises(OSError, match="read failed"):
            next(stream)
        for bad in ("text", b"text", [None]):
            with pytest.raises(TypeError, match="string"):
                list(client.iter_redact(bad))
        for size in (0, -1, True, 1.5):
            with pytest.raises((TypeError, ValueError), match="batch_size"):
                list(client.iter_redact([], batch_size=size))


def test_custom_terms_with_multiline_records_and_distinct_placeholders():
    text = "[CUSTOM_1] North\nShore, North\nShore"
    options = RedactionOptions(
        custom_terms=("North\nShore",), consistent_placeholders=False
    )
    with Redact(backend="python", default_options=options) as client:
        first, repeat = client.iter_redact([text, text])
        assert first.redacted_text == "[CUSTOM_1] [CUSTOM_2], [CUSTOM_3]"
        assert first == repeat
        assert repeat.restore(repeat.redacted_text) == text
        assert not client.redaction(text, RedactionOptions())


def test_limits_apply_before_models_and_blank_bypass(monkeypatch):
    options = RedactionOptions(max_chars=3)
    monkeypatch.setattr(_presidio, "create_analyzer", Mock(side_effect=AssertionError))
    with Redact(backend="python", default_options=options) as client:
        assert client.redaction("🚲é!").original_text == "🚲é!"
        with pytest.raises(ValueError, match="max_chars"):
            client.redaction("word", RedactionOptions(max_chars=3, high_recall=True))
        with pytest.raises(ValueError, match="max_chars"):
            client.redact_many(["    "])
        with pytest.raises(ValueError, match="max_chars"):
            redact_structured("word", options)
    with pytest.raises(RuntimeError, match="closed"):
        client.redaction("")
    for bad in (0, -1, False, 2.5):
        with pytest.raises((ValueError, TypeError), match="max_chars"):
            RedactionOptions(max_chars=bad)
