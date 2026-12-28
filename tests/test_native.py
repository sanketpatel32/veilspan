"""Native acceleration must preserve the original detectors and restore map."""

import pickle
import sys
from unittest.mock import Mock

import pytest

from veilspan import (
    Label,
    RedactionOptions,
    _patterns,
    _rules,
    redact_structured,
    redact_text,
)


def test_prefilter_keeps_each_detector_in_isolation(monkeypatch):
    pytest.importorskip("re2")
    assert _rules._prefilter is not None
    assert _rules._prefilter("nothing to mask") == set()
    examples = (
        "API_KEY=demo-only-value",
        "Authorization: Bearer JustAnExample",
        "redis://:demo@example.invalid/0",
        "-----BEGIN PRIVATE KEY-----\nexample\n-----END PRIVATE KEY-----",
        "ghp_" + "example_only_12345678",
        "I am twenty.",
        "Age: 27",
        "35yo",
        "four years old",
        "Patient 27F",
        "A woman of 30 years",
        "P.O. Box 409",
        "42 North St.",
        "Lives at Unit 4, Test City.",
        "42 Sector 14, Sample City 411001",
        "DOB: 3/4",
        "3rd September 2000",
        "2001-09-22",
        "Call +44 20 7946 0958",
        "(202) 555-0193",
        "Mobile: 9000000000",
        "4111 1111 1111 1111",
        "GB29 NWBK 6016 1331 9268 19",
        "EMP-123456",
        "Customer ID: TEST-1234",
        "UPI: test@bank",
        "123-45-6789",
    )
    fast = [redact_structured(text) for text in examples]
    monkeypatch.setattr(_rules, "_prefilter", None)
    for text, result in zip(examples, fast, strict=True):
        expected = redact_structured(text)
        assert expected, text
        assert result == expected
        assert result.restore(result.redacted_text) == text


def test_missing_or_incomplete_scan_uses_all_rules(monkeypatch):
    re2 = pytest.importorskip("re2")
    matcher = Mock()
    matcher.Add.side_effect = range(100)
    matcher.Match.side_effect = [None, [], [1]]
    monkeypatch.setattr(re2.Set, "SearchSet", lambda: matcher)
    monkeypatch.setattr(_rules, "_prefilter", _rules._build_filter())
    for _ in range(3):
        assert redact_structured("35yo").redacted_text == "[AGE_1]yo"


def test_ambiguous_unicode_and_filtered_inputs_skip_re2(monkeypatch):
    scan = Mock(side_effect=AssertionError("unexpected native scan"))
    monkeypatch.setattr(_rules, "_prefilter", scan)
    assert (
        redact_structured("🌱 ४२ Maple Road").redacted_text == "🌱 [STREET_ADDRESS_1]"
    )
    only = RedactionOptions(labels={Label.AGE, Label.EMAIL})
    assert redact_structured("Age: 27", only).redacted_text == "Age: [AGE_1]"
    for char in ("İ", "ı", "ſ", "K", "\ud800", "\udfff", "９"):
        assert redact_text(char + " a@example.org") == char + " [EMAIL_1]"
    assert (
        redact_text("SWİFT: ABCDUS33", RedactionOptions(profile="finance"))
        == "SWİFT: [SWIFT_CODE_1]"
    )


@pytest.mark.parametrize(
    "text,expected",
    [
        ("💚 Dear 刘 冬, phone: +12025550123", "💚 Dear [PERSON_1], phone: [PHONE_1]"),
        ("Hello Élodie Green, age: 35", "Hello [PERSON_1], age: [AGE_1]"),
        ("Dear O’Neil Green, thanks", "Dear [PERSON_1], thanks"),
        ("📨 A 29 year old", "📨 A [AGE_1] year old"),
        ("He’s turning twenty-one.", "He’s turning [AGE_1]."),
        ("明 Age: 32, X_api_key=sample-demo", "明 Age: [AGE_1], X_api_key=[API_KEY_1]"),
        ("Bank_routing_number: 123456789", "Bank_routing_number: [ROUTING_NUMBER_1]"),
        ("✓ email me@example.org", "✓ email [EMAIL_1]"),
    ],
)
def test_prefilter_preserves_unicode_offsets(text, expected, monkeypatch):
    if _rules._prefilter is not None:
        scanner = Mock(wraps=_rules._prefilter)
        monkeypatch.setattr(_rules, "_prefilter", scanner)
    result = redact_structured(text)
    if _rules._prefilter is not None:
        scanner.assert_called_once_with(text)
    assert result.redacted_text == expected
    assert result.restore(expected) == text
    assert all(text[item.start : item.end] == item.original for item in result)
    monkeypatch.setattr(_rules, "_prefilter", None)
    assert redact_structured(text) == result


@pytest.mark.parametrize("length", [0, 191, 192, 4096])
def test_field_matchers_agree_across_native_threshold(length, monkeypatch):
    text = (
        " " * length
        + "First Name: JO\nAddress: 42 Maple Road\nHELLO Ana Bell,\n"
        + "Date: FEBRUARY 29, 2024\nX_Api_Key=example-key\n"
        + "?token=very-secret&limit=1"
    )
    native = redact_structured(text)
    assert [i.original for i in native] == [
        "JO",
        "42 Maple Road",
        "Ana Bell",
        "FEBRUARY 29, 2024",
        "example-key",
        "very-secret",
    ]
    monkeypatch.setattr(_patterns, "_compile", None)
    monkeypatch.setattr(_rules, "_prefilter", None)
    assert redact_structured(text) == native


@pytest.mark.parametrize("reuse", [True, False])
@pytest.mark.parametrize("prefix", ["", "[EMAIL_1] "])
def test_email_batches_keep_rule_metadata_and_reserved_tokens(reuse, prefix):
    options = RedactionOptions(labels={Label.EMAIL}, consistent_placeholders=reuse)
    text = prefix + "a@example.org b@example.org a@example.org"
    start = 2 if prefix else 1
    tokens = [f"[EMAIL_{n}]" for n in (start, start + 1, start if reuse else start + 2)]
    result = redact_structured(text, options)
    assert (
        result.redacted_text == redact_text(text, options) == prefix + " ".join(tokens)
    )
    assert result.summary()["by_source"] == {"rule": 3}
    assert result.restore(result.redacted_text) == text
    assert all(text[i.start : i.end] == i.original for i in result)


def test_large_term_index_is_private_reusable_and_matches_fallback(monkeypatch):
    pytest.importorskip("ahocorasick_rs")
    terms = ("aba", "ba", "🔒", "Élodie", "\0B", "site.org next")
    terms += tuple(f"private term {n}" for n in range(100))
    options = RedactionOptions(custom_terms=terms)
    text = "🔒 [CUSTOM_1] Élodie ababa\0B a@site.org next private term 98"
    index = options._term_index
    assert index is not None
    result = redact_structured(text, options)
    assert options._term_index is index
    assert result.restore(result.redacted_text) == text
    assert result.redacted_text == (
        "[CUSTOM_2] [CUSTOM_1] [CUSTOM_3] [CUSTOM_4][CUSTOM_5] [EMAIL_1] [CUSTOM_6]"
    )
    monkeypatch.setitem(sys.modules, "ahocorasick_rs", None)
    portable = pickle.loads(pickle.dumps(options))
    assert portable == options
    assert portable._term_index is None
    assert redact_structured(text, portable) == result


def test_small_term_lists_do_not_need_an_index():
    options = RedactionOptions(custom_terms=("aba",))
    assert redact_structured("ababa", options).redacted_text == "[CUSTOM_1]"
    assert options._term_index is None


def test_portable_dictionary_matches_all_overlaps_and_omits_index_on_pickle(
    monkeypatch,
):
    monkeypatch.setitem(sys.modules, "ahocorasick_rs", None)
    terms = tuple(f"Case {i:04}" for i in range(100)) + (
        "Case 0",
        "Case 00",
        "aba",
        "ba",
        "🔒é",
        "\ud800",
    )
    opts = RedactionOptions(labels={Label.CUSTOM}, custom_terms=terms)
    text = "🔒é Case 0021 ababa \ud800 Case 0000 [CUSTOM_1]"
    expected = sorted(
        (start, start + len(term))
        for term in terms
        for start in range(len(text))
        if text.startswith(term, start)
    )
    assert sorted((s.start, s.end) for s in _rules.detect(text, opts)) == expected
    assert opts._term_groups and "_term_groups" not in vars(
        pickle.loads(pickle.dumps(opts))
    )
    result = redact_structured(text, opts)
    assert result.restore(result.redacted_text) == text
    assert (
        result.redacted_text
        == "[CUSTOM_2] [CUSTOM_3] [CUSTOM_4] [CUSTOM_5] [CUSTOM_6] [CUSTOM_1]"
    )


def test_portable_dictionary_handles_dense_and_long_prefixes(monkeypatch):
    monkeypatch.setitem(sys.modules, "ahocorasick_rs", None)
    ids = tuple(f"aaaa{i:03}" for i in range(100))
    opts = RedactionOptions(labels={Label.CUSTOM}, custom_terms=ids)
    text = "a" * 1000 + "042"
    assert redact_text(text, opts) == "a" * 996 + "[CUSTOM_1]"
    long = "a" * 1000
    opts = RedactionOptions(labels={Label.CUSTOM}, custom_terms=(*ids, long))
    assert not opts._term_groups
    assert redact_text(text, opts) == "[CUSTOM_1]"


def test_custom_windows_cover_boundary_once_and_preserve_surrogates(monkeypatch):
    monkeypatch.setattr(_rules, "_TERM_WINDOW", 8)
    terms = ("🔒March", "March", "arch") + tuple(f"item {i}" for i in range(50))
    options = RedactionOptions(custom_terms=terms, labels={Label.CUSTOM})
    text = "123456🔒March 123🔒March"
    assert len(list(_rules.detect(text, options))) == 6
    result = redact_structured(text, options)
    assert result.redacted_text == "123456[CUSTOM_1] 123[CUSTOM_1]"
    assert result.restore(result.redacted_text) == text
    assert (
        redact_structured("\ud800" + text, options).redacted_text
        == "\ud800" + result.redacted_text
    )
    unusual = RedactionOptions(custom_terms=terms + ("\ud800",))
    assert redact_structured("\ud800", unusual).redacted_text == "[CUSTOM_1]"
