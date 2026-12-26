"""Check both exact boundaries and complete masking by adjacent spans."""

from compare import score


def test_metrics():
    rows = [("abcdefg", {(0, 4): "name", (5, 6): "id"})]
    result = score(rows, lambda _: {(0, 2), (2, 4), (5, 6), (6, 7)})
    assert result["precision"] == 0.25
    assert result["recall"] == 0.5
    assert result["f1"] == 1 / 3
    assert result["full_recall"] == 1
    assert result["extra_rate"] == 0.5
    assert score(rows, lambda _: {(0, 3)})["full_recall"] == 0
    assert score(rows, lambda _: set())["f1"] == 0
