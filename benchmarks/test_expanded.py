"""Reproduce selection and scoring decisions without fetching the corpora."""

import csv
import json
from pathlib import Path
from statistics import median

import numpy as np
import pytest
from compare import RUN_OFFSETS, SYSTEMS
from expanded import FRESH, SOURCES, parse, supplement
from metrics import f1_intervals, timing
from summary import SOURCE, summary_rows


def test_mozilla_replacement_policy():
    row = {
        "text": "Kim in Rome",
        "spans": [
            {"start": 0, "end": 3, "label": "PERSON", "type": "PERSON"},
            {"start": 7, "end": 11, "label": "LOCATION", "type": "LOCATION"},
        ],
    }
    assert parse("mozilla", row) == ("Kim in Rome", {(0, 3): "name"})


def test_new_annotation_formats():
    row = {
        "generated_text": "A B",
        "pii_spans": "[{'start': 0, 'end': 1, 'label': 'name'}]",
    }
    assert parse("finance", row) == ("A B", {(0, 1): "name"})
    span = {"start": 2, "end": 4, "type": "person"}
    assert parse("ylemis", {"text": "📝 Jo", "entities": [span]})[1] == {(2, 4): "name"}
    with pytest.raises(ValueError, match="duplicate_span"):
        parse("ylemis", {"text": "📝 Jo", "entities": [span, span]})
    with pytest.raises(ValueError, match="invalid_offset"):
        parse("tamarillo", {"text": "X", "spans": [{**span, "label": "PERSON"}]})


def test_filtering_before_scoring(tmp_path, monkeypatch):
    records = [
        {"text": text, "language": lang, "entities": []}
        for text, lang in [
            ("prior", "en-IN"),
            ("test", "hi"),
            ("keep", "en-IN"),
            ("keep", "en-IN"),
        ]
    ]
    source = tmp_path / "fixture.jsonl"
    source.write_text("\n".join(map(json.dumps, records)), encoding="utf8")
    monkeypatch.setattr("expanded.dataset_path", lambda *args: source)
    rows, meta = supplement("ylemis", {"prior"})
    assert rows == [("keep", {})]
    assert meta["skipped"] == {"duplicate_text": 2, "other_language": 1}


def test_paired_f1_bootstrap_uses_counts():
    # One labeled value in A and three in B. Equal weighting of each
    # document's F1 would incorrectly give the baseline 0.5.
    counts = {
        ("a", "stable"): np.array([[1, 1, 1, 1]]),
        ("a", "other"): np.array([[1, 1, 1, 1]]),
        ("b", "stable"): np.array([[3, 0, 3, 0]]),
        ("b", "other"): np.array([[3, 3, 3, 3]]),
    }
    ci = f1_intervals(counts, ["a", "b"], ["other", "stable"])
    assert ci["stable"]["f1_ci"] == [0.25, 0.25]
    assert ci["other"]["delta_vs_stable_ci"] == [0.75, 0.75]
    assert ci["stable"]["delta_vs_stable_ci"] == [0.0, 0.0]


def test_pooled_quantile_uses_all_latencies():
    passes = [[1_000_000] * 19 + [100_000_000]] * 3
    measured = timing(passes, 20)
    assert measured["median_ms"] == measured["p95_ms"] == 1.0
    assert measured["p99_ms"] == 100.0


def test_expanded_report():
    report = json.loads(
        Path(__file__).with_name("results-expanded-v0.3.0.json").read_text()
    )
    assert sorted(RUN_OFFSETS) == list(range(len(SYSTEMS)))
    assert report["passes"] == len(RUN_OFFSETS) == 6
    with SOURCE.with_suffix(".csv").open(encoding="utf8") as stream:
        published = list(csv.DictReader(stream))
    assert len(published) == 42
    assert all(
        float(r["min_docs_s"]) <= float(r["docs_s"]) <= float(r["max_docs_s"])
        for r in published
    )
    assert published == [
        {k: str(v) for k, v in row.items()} for row in summary_rows(report)
    ]
    assert set(report["datasets"]) == set(FRESH) | set(SOURCES)
    panels = list(report["sets"].values())
    assert sum(p["documents"] for p in panels) == 15752
    assert sum(p["gold"] for p in panels) == 81100
    for name, source in report["datasets"].items():
        assert len(bytes.fromhex(source["row_index_sha256"])) == 32
        if name in SOURCES:
            assert (
                source["repo"],
                source["revision"],
                source["sha256"],
                source["file"],
            ) == SOURCES[name]
    for detector in report["systems"]:
        pooled = report["pooled_timing"][detector]
        for series in ("first_ms_by_run", "resident_mib_by_run"):
            assert len(report["systems"][detector][series]) == report["passes"]
        assert len(pooled["docs_s_by_run"]) == report["passes"]
        assert pooled["docs_s"] == median(pooled["docs_s_by_run"])
        assert 0 < pooled["median_ms"] <= pooled["p95_ms"] <= pooled["p99_ms"]
        for i, rate in enumerate(pooled["docs_s_by_run"]):
            elapsed = sum(
                p["documents"] / p["results"][detector]["docs_s_by_run"][i]
                for p in panels
            )
            assert rate == pytest.approx(15752 / elapsed)
        for panel in panels:
            row = panel["results"][detector]
            assert len(row["docs_s_by_run"]) == report["passes"]
            assert row["docs_s"] == median(row["docs_s_by_run"])
            assert (
                0
                <= row["unlabeled_changed"]
                <= panel["documents"] - row["positive_docs"]
            )
            assert (
                row["gold"]
                == panel["gold"]
                == sum(s["gold"] for s in row["by_type"].values())
            )
            assert row["f1"] == pytest.approx(
                2 * row["exact"] / (row["gold"] + row["predicted"])
            )
            assert 0 <= row["leak_docs"] <= row["positive_docs"] <= panel["documents"]
            assert (
                row["missed"] + row["fully_covered"] + row["partial"] == panel["gold"]
            )
