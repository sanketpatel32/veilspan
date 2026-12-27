"""Cross-detector, client lifecycle, and optional dependency contracts."""

import os
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from veilspan import Label, Redact, RedactionOptions, _presidio, redact_structured
from veilspan._spans import Span, mask
from veilspan.client import _decode


def test_union_handles_nested_crossing_and_adjacent():
    text = "🚲abcdefghijk"
    spans = [
        Span(3, 7, Label.PERSON, 0.8, "presidio"),
        Span(1, 4, Label.EMAIL, 0.9, "cli"),
        Span(4, 5, Label.OTHER),
        Span(6, 10, Label.BANK_ACCOUNT),
        Span(10, 12, Label.DATE),
    ]
    result = mask(text, spans, RedactionOptions())
    assert result.redacted_text == "🚲[EMAIL_1][DATE_1]"
    assert [x.span for x in result] == [(1, 10), (10, 12)]
    assert result.items[0].source == "combined"
    assert result.items[0].confidence == 0.8
    assert result.restore(result.redacted_text) == text
    filtered = mask(text, spans, RedactionOptions(labels=frozenset({Label.EMAIL})))
    assert filtered.redacted_text == "🚲[EMAIL_1]defghijk"


def test_tie_favors_specific_local_field():
    result = _decode(
        "ABCDGB22",
        {
            "redacted": "[BANK_ACCOUNT_1]",
            "items": [
                {
                    "placeholder": "[BANK_ACCOUNT_1]",
                    "original": "ABCDGB22",
                    "label": "BANK_ACCOUNT",
                    "confidence": 1,
                }
            ],
        },
        RedactionOptions(),
        [Span(0, 8, Label.SWIFT_CODE)],
    )
    assert result.redacted_text == "[SWIFT_CODE_1]"


def test_batches_only_reuse_identical_strings_inside_one_call():
    mock = Mock()
    mock.redaction.side_effect = redact_structured
    text = "sample@example.net"
    results = Redact.redact_many(mock, [text, "another", text])
    assert mock.redaction.call_count == 2
    assert [r.original_text for r in results] == [text, "another", text]
    results[0].items.clear()
    assert len(results[-1].items) == 1
    Redact.redact_many(mock, iter([text]))
    assert mock.redaction.call_count == 3
    with pytest.raises(TypeError):
        Redact.redact_many(mock, text)
    with pytest.raises(TypeError):
        Redact.redact_many(mock, [None])


def test_presidio_mapping():
    analyzer = Mock()
    analyzer.analyze.return_value = [
        SimpleNamespace(start=0, end=2, entity_type="PERSON", score=0.75),
        SimpleNamespace(start=3, end=9, entity_type="EMAIL_ADDRESS", score=0.75),
        SimpleNamespace(start=10, end=12, entity_type="NEW_ENTITY", score=0.7),
    ]
    matches = list(_presidio.analyze(analyzer, "Ed q@t.co 87"))
    assert [s.label for s in matches] == [Label.PERSON, Label.EMAIL, Label.OTHER]
    assert all(s.source == "presidio" for s in matches)


@pytest.mark.skipif(not os.environ.get("VEILSPAN_LIVE"), reason="requires CLI")
def test_live_profiles_and_failure_recovery(monkeypatch):
    with Redact() as client:
        text = "🚲 EMP-991234 2024-12-03. Bank account number: 652139."
        opts = RedactionOptions(profile="finance")
        result, repeat = client.redact_many([text, text], opts)
        assert result == repeat
        assert all(
            i not in result.redacted_text
            for i in ["EMP-991234", "2024-12-03", "652139"]
        )
        assert result.restore(result.redacted_text) == text
        high = RedactionOptions(high_recall=True)
        monkeypatch.setattr(
            _presidio,
            "create_analyzer",
            Mock(side_effect=RuntimeError("missing model")),
        )
        with pytest.raises(RuntimeError, match="missing model"):
            client.redaction(text, high)
        assert client.redaction(text, opts) == result


@pytest.mark.skipif(
    not os.environ.get("VEILSPAN_HIGH_RECALL"),
    reason="requires optional English analyzer and CLI",
)
def test_high_recall_live():
    with Redact(default_options=RedactionOptions(high_recall=True)) as client:
        text = "Alan Jones was born on July 20, 1981. Email aj@example.net"
        result = client.redaction(text)
        assert result.restore(result.redacted_text) == text
        assert "aj@example.net" not in result.redacted_text
        assert any(i.source == "presidio" for i in result)
        second = client.redaction(
            text, RedactionOptions(high_recall=True, labels=frozenset({Label.EMAIL}))
        )
        assert [item.label for item in second] == [Label.EMAIL]
