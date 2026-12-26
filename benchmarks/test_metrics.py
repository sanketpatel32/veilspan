"""Check boundaries, leak accounting, dataset validation and time units."""

import numpy as np
import pytest
from corpus import annotations
from metrics import delta_ci, normalize, score, timing


def test_metrics():
    rows = [("abcdefg", {(0, 4): "name", (5, 6): "id"})]
    result, _ = score(rows, [[(0, 2), (2, 4), (5, 6), (6, 7)]])
    assert result["precision"] == 0.25
    assert result["recall"] == 0.5
    assert result["f1"] == 1 / 3
    assert result["full_recall"] == 1
    assert result["extra_rate"] == 0.5
    assert result["leak_docs"] == 0
    assert result["exposed_rate"] == 0
    assert result["direct_recall"] == 1

    partial, _ = score(rows, [[(0, 3)]])
    assert partial["full_recall"] == 0
    assert partial["missed"] == 1 and partial["partial"] == 1
    assert partial["by_type"]["name"]["partial"] == 1
    assert partial["exposed_rate"] == 2 / 5
    assert partial["leak_rate"] == 1
    assert score(rows, [[]])[0]["f1"] == 0


def test_merge_and_denominators():
    assert normalize([(0, 4), (3, 6), (6, 7), (1, 3)]) == {(0, 6), (6, 7)}
    result, _ = score(
        [("clean", {}), ("12345678", {(0, 6): "name"})], [[], [(0, 5), (2, 6), (0, 5)]]
    )
    assert result["f1"] == 1
    assert result["raw_f1"] == 0
    assert result["positive_docs"] == 1
    with pytest.raises(ValueError):
        score([("abc", {})], [[(1, 5)]])
    with pytest.raises(ValueError):
        score([("abc", {})], [])


def test_timing_and_paired_intervals():
    stats = timing([[1_000_000, 3_000_000], [2_000_000, 2_000_000]], 10)
    assert stats["median_ms"] == 2
    assert stats["p95_ms"] == stats["p99_ms"] == 3
    assert stats["docs_s"] == 500 and stats["chars_s"] == 2500
    assert delta_ci(np.array([[2, 0], [2, 1]]), np.array([[2, 1], [2, 2]])) == [
        0.5,
        0.5,
    ]
    with pytest.raises(ValueError):
        delta_ci(np.array([[1, 0]]), np.array([[2, 1]]))


def test_ambiguous_or_invalid_data_rejected():
    with pytest.raises(ValueError, match="ambiguous"):
        annotations(
            {"text": "A A", "entities": "[{'entity': 'A', 'types':['name']}]"}, "gretel"
        )
    ann = {"text": "A", "label": "name", "start": 0, "end": 1}
    with pytest.raises(ValueError, match="duplicate"):
        annotations({"text": "A", "spans": str([ann, ann])}, "nemotron")
    with pytest.raises(ValueError, match="offset"):
        annotations({"text": "B", "spans": str([ann])}, "nemotron")
