"""Native acceleration must preserve the original detectors and restore map."""

import pickle
import sys
from unittest.mock import Mock

import pytest

from veilspan import Label, RedactionOptions, _rules, redact_structured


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


def test_unicode_and_filtered_inputs_skip_re2(monkeypatch):
    scan = Mock(side_effect=AssertionError("unexpected native scan"))
    monkeypatch.setattr(_rules, "_prefilter", scan)
    assert (
        redact_structured("🌱 ४२ Maple Road").redacted_text == "🌱 [STREET_ADDRESS_1]"
    )
    only = RedactionOptions(labels={Label.AGE, Label.EMAIL})
    assert redact_structured("Age: 27", only).redacted_text == "Age: [AGE_1]"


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
