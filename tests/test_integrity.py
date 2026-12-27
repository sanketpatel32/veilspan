"""Preserve original values under mixed scripts, filters, repetitions and failures."""

import random
import sys

import pytest

from veilspan import Label, RedactionOptions, _presidio, redact_structured
from veilspan._spans import Span, mask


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
        assert all(item.placeholder not in text for item in result)
        assert result.summary()["characters_masked"] == len(expected)


def test_many_distinct_values_and_large_placeholder_collision():
    text = " ".join(f"[EMAIL_{i + 1}] example{i}@example.org" for i in range(1000))
    result = redact_structured(text)
    assert len(result) == 1000
    assert result.items[0].placeholder == "[EMAIL_1001]"
    assert result.items[-1].placeholder == "[EMAIL_2000]"
    assert result.restore(result.redacted_text) == text
