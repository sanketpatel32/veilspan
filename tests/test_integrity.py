"""Preserve original values under mixed scripts, filters, repetitions and failures."""

import random
import sys

import pytest

from veilspan import Label, RedactionOptions, _presidio, redact_structured, redact_text
from veilspan._spans import Span, mask, render


def test_offline_extra_is_explicit(monkeypatch):
    monkeypatch.setitem(sys.modules, "presidio_analyzer", None)
    with pytest.raises(RuntimeError, match="high-recall"):
        _presidio.create_analyzer()


def test_no_cli_or_model_required_for_structured(monkeypatch):
    monkeypatch.delenv("VEILSPAN_CLI", raising=False)
    monkeypatch.setenv("PATH", "")
    monkeypatch.setitem(sys.modules, "spacy", None)
    text = "新しい予約 2024-11-04T21:04:17Z / café 📝 alice@example.org"
    result = redact_structured(text)
    assert [item.label for item in result] == [Label.DATE, Label.TIME, Label.EMAIL]
    assert result.restore(result.redacted_text) == text
    assert "alice" not in repr(result)
    assert "alice" not in str(result.summary())


def test_merge_covers_every_selected_character():
    rng = random.Random(36)
    text = "e\u0301é ❤️. कुछ, 你好 👁️\nabc:\t[DATE_1] [DATE_10]" * 2
    labels = [Label.DATE, Label.EMAIL, Label.IDENTIFIER, Label.BANK_ACCOUNT]
    for _ in range(200):
        spans = []
        for _ in range(rng.randint(1, 30)):
            start = rng.randrange(len(text))
            spans.append(
                Span(
                    start,
                    min(len(text), start + rng.randint(1, 20)),
                    rng.choice(labels),
                )
            )
        opts = RedactionOptions(labels=frozenset(rng.sample(labels, rng.randrange(5))))
        result = mask(text, spans, opts)
        expected = {
            i for s in spans if s.label in opts.labels for i in range(s.start, s.end)
        }
        output = [i for item in result for i in range(item.start, item.end)]
        assert output == sorted(expected)
        assert result.restore(result.redacted_text) == text
        assert render(text, spans, opts) == result.redacted_text
        assert all(item.placeholder not in text for item in result)
        assert result.summary()["characters_masked"] == len(expected)


def test_many_distinct_values_and_large_placeholder_collision():
    text = " ".join(f"[EMAIL_{i + 1}] example{i}@example.org" for i in range(1000))
    result = redact_structured(text)
    assert len(result) == 1000
    assert result.items[0].placeholder == "[EMAIL_1001]"
    assert result.items[-1].placeholder == "[EMAIL_2000]"
    assert result.restore(result.redacted_text) == text


@pytest.mark.parametrize("reuse", [True, False])
def test_text_only_matches_reversible_output_without_items(monkeypatch, reuse):
    text = "🔒 [EMAIL_1] me@example.org me@example.org ababa"
    opts = RedactionOptions(consistent_placeholders=reuse, custom_terms=("aba",))
    expected = redact_structured(text, opts).redacted_text

    class ForbiddenItem:
        def __init__(self, *args):
            pytest.fail("Text-only redaction allocated a restore item")

    monkeypatch.setattr("veilspan._spans.RedactionItem", ForbiddenItem)
    assert redact_text(text, opts) == expected
    assert redact_text("no changes") == "no changes"
    assert redact_text("EMail me@example.org") == "EMail [EMAIL_1]"


def test_text_only_rejects_invalid_calls():
    with pytest.raises(ValueError, match="max_chars"):
        redact_text("oversized", RedactionOptions(max_chars=4))
    with pytest.raises(ValueError, match="high_recall"):
        redact_text("hello", RedactionOptions(high_recall=True))
    with pytest.raises(TypeError, match="string"):
        redact_text(b"hello")


def test_equal_starts_resolve_before_crossing_confidence():
    spans = [
        Span(0, 4, Label.USERNAME, 0.9, "cli"),
        Span(2, 5, Label.DATE, 0.1, "presidio"),
        Span(2, 8, Label.EMAIL, 0.8, "cli"),
        Span(2, 8, Label.CUSTOM),
        Span(2, 8, Label.OTHER),
    ]
    (first,) = mask("abcdefgh", spans, RedactionOptions())
    assert first.source == "combined" and first.confidence == 0.9
    (second,) = mask("abcdefgh", spans[1:], RedactionOptions())
    assert second.label == Label.CUSTOM
