"""Offline contract tests plus opt-in tests against the published CLI."""

import os
from concurrent.futures import ThreadPoolExecutor

import pytest

from veilspan import Label, Redact, RedactionOptions
from veilspan.client import _decode


def email(value, n=1):
    return {
        "original": value,
        "label": "EMAIL",
        "confidence": 1,
        "placeholder": f"[EMAIL_{n}]",
    }


def test_literal_token_unicode_and_repeated_value():
    value = "test@example.org"
    text = f"🔒 [EMAIL_1] {value}\n{value}"
    data = {
        "items": [email(value), email(value, 2)],
        "redacted": "🔒 [EMAIL_1] [EMAIL_1]\n[EMAIL_2]",
    }
    result = _decode(text, data, RedactionOptions())
    assert result.redacted_text == "🔒 [EMAIL_1] [EMAIL_2]\n[EMAIL_2]"
    assert result.restore(result.redacted_text) == text
    assert all(text[i.start : i.end] == value for i in result)
    assert value not in repr(result)
    unique = _decode(text, data, RedactionOptions(consistent_placeholders=False))
    assert unique.redacted_text.endswith("[EMAIL_2]\n[EMAIL_3]")


def test_only_second_occurrence_is_masked():
    data = {"items": [email("a@b.co")], "redacted": "a@b.co [EMAIL_1]"}
    text = "a@b.co a@b.co"
    assert _decode(text, data, RedactionOptions()).items[0].start == 7
    assert not _decode(text, data, RedactionOptions(labels=frozenset({Label.PHONE})))


def test_cannot_silently_lose_input():
    for items in ([], [email("a@b.co")], [email("")]):
        with pytest.raises(ValueError):
            _decode(
                "Hello", {"items": items, "redacted": "[EMAIL_1]"}, RedactionOptions()
            )


def test_missing_cli(monkeypatch):
    monkeypatch.delenv("VEILSPAN_CLI", raising=False)
    monkeypatch.setenv("PATH", "")
    with pytest.raises(FileNotFoundError, match="VEILSPAN_CLI"):
        Redact()


@pytest.mark.skipif(
    not os.environ.get("VEILSPAN_LIVE"), reason="requires official CLI and model"
)
def test_live():
    with Redact.from_pretrained() as client:
        for text in [
            "",
            "\t\n",
            "🚲 Élodie: [EMAIL_1] alice@example.com.\n",
            "a@example.org " * 200,
        ]:
            result = client.redaction(text)
            assert result.restore(result.redacted_text) == text
            assert "@" not in result.redacted_text
            assert all(text[i.start : i.end] == i.original for i in result)
        with ThreadPoolExecutor(max_workers=3) as pool:
            inputs = [f"Contact user{i}@example.com." for i in range(10)]
            for result, raw in zip(
                pool.map(client.redaction, inputs), inputs, strict=True
            ):
                assert result.restore(result.redacted_text) == raw
                assert result.items[-1].label == Label.EMAIL
    with pytest.raises(RuntimeError, match="closed"):
        client.redaction("Example")
