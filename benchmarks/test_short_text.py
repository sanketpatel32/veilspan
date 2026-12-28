"""Offline checks for the short-message test and its aggregate artifacts."""

import csv
import hashlib
import json
from pathlib import Path
from statistics import median

import pytest
import short_text
from compare import RELEASE_SHA256, SYSTEMS
from summary import NAMES

HERE = Path(__file__).resolve().parent


def test_measured_calls_return_complete_text():
    calls = []
    texts = [f"message {i}" for i in range(15)]

    def redact(text):
        calls.append(text)
        return "masked" if text.endswith("0") else text

    times, changed = short_text.measure(redact, texts)
    assert changed == 2
    assert calls == texts[: short_text.WARMUP] + texts * short_text.PASSES
    assert len(times) == short_text.PASSES
    assert all(len(run) == len(texts) for run in times)


@pytest.mark.parametrize("output", [None, [], [(0, 3)], "", "  "])
def test_positions_or_blank_text_are_not_redactions(output):
    with pytest.raises(ValueError, match="non-empty text"):
        short_text.measure(lambda _: output, ["message"])


def test_reject_changes_between_passes():
    counter = iter(range(100))
    with pytest.raises(ValueError, match="changed between passes"):
        short_text.measure(lambda _: str(next(counter)), ["message"])


def test_short_text_report_matches_pinned_wheel_and_sources(tmp_path):
    report = json.loads((HERE / "short-text-v0.3.0.json").read_text(encoding="utf8"))
    earlier = json.loads(
        (HERE / "results-expanded-v0.3.0.json").read_text(encoding="utf8")
    )
    wheel = HERE.parent / "try/vendor/veilspan-0.3.0-py3-none-any.whl"
    assert (
        report["release_wheel_sha256"]
        == RELEASE_SHA256
        == hashlib.sha256(wheel.read_bytes()).hexdigest()
    )
    assert report["documents"] == len(report["sources"]) * short_text.PER_SOURCE == 120
    assert (
        report["labels"]
        == sum(row["labels"] for row in report["sources"].values())
        == 431
    )
    assert report["length_bounds"] == [short_text.MIN_CHARS, short_text.MAX_CHARS]
    assert report["warmup_documents"] == short_text.WARMUP
    assert report["passes"] == short_text.PASSES
    assert report["sources"].keys() == earlier["datasets"].keys()
    for ds, data in report["sources"].items():
        assert data["revision"] == earlier["datasets"][ds]["revision"]
        assert len(data["row_index_sha256"]) == 64
    assert set(report["results"]) == set(SYSTEMS)
    for system, row in report["results"].items():
        if system in {"balanced", "high_recall", "structured"}:
            assert row["versions"]["veilspan"] == "0.3.0"
        assert row["gold"] == report["labels"]
        assert row["fully_covered"] + row["partial"] + row["missed"] == row["gold"]
        assert sum(x["gold"] for x in row["by_type"].values()) == row["gold"]
        assert len(row["docs_s_by_run"]) == report["passes"]
        assert row["docs_s"] == median(row["docs_s_by_run"])
        assert 0 < row["median_ms"] <= row["p95_ms"] <= row["p99_ms"]
        assert row["chars_s"] == pytest.approx(
            row["docs_s"] * report["characters"] / report["documents"]
        )
        assert row["recall"] == row["exact"] / report["labels"]
        assert row["precision"] == row["exact"] / row["predicted"]
        assert row["f1"] == pytest.approx(
            2 * row["exact"] / (report["labels"] + row["predicted"])
        )
        assert 0 < row["changed_documents"] <= report["documents"]
        assert not {"texts", "spans", "outputs", "predictions"}.intersection(row)
    versions = report["results"]["presidio"]["versions"]
    assert versions["presidio-analyzer"] == versions["presidio-anonymizer"]
    short_text.write_report(report, tmp_path / "short-text-v0.3.0")
    source = (HERE / "short-text-v0.3.0.csv").read_text(encoding="utf8")
    assert (tmp_path / "short-text-v0.3.0.csv").read_text(encoding="utf8") == source
    rows = list(csv.DictReader(source.splitlines()))
    assert [r["system"] for r in rows] == sorted(
        SYSTEMS, key=lambda k: -report["results"][k]["docs_s"]
    )
    assert all(r["configuration"] == NAMES[r["system"]] for r in rows)


def test_parallel_results_compare_distinct_messages_against_one_client():
    report = json.loads((HERE / "parallel-v0.3.0.json").read_text(encoding="utf8"))
    short = json.loads((HERE / "short-text-v0.3.0.json").read_text(encoding="utf8"))
    for key in ("release_wheel_sha256", "documents", "sources", "warmup_documents"):
        assert report[key] == short[key]
    wait = report["separate_wait_probe"]
    assert 0 < wait["blocked_ms"] <= wait["elapsed_ms"]
    for mode in ("per_row_ms", "per_file_ms"):
        timings = report["csv_elapsed"][mode]
        assert len(timings) == 3 and min(timings) > 0
    fields = report["fields"]
    assert fields["values"] == short["labels"] == 431
    assert fields["unique"] == 399
    assert (
        0
        < fields["model_calls"]["whole_field"]
        < fields["model_calls"]["balanced"]
        <= fields["unique"]
    )
    for timings in fields["elapsed_ms"].values():
        assert len(timings) == 4 and min(timings) > 0
    results = report["results_by_client_count"]
    assert set(results) == {"1", "2", "4"}
    for row in results.values():
        assert len(row["elapsed_ms"]) == len(row["model_rss_mib"]) == 3
        assert min(row["model_rss_mib"]) > 0
        assert row["docs_s"] == pytest.approx(120_000 / median(row["elapsed_ms"]))
        assert row["speedup"] == pytest.approx(row["docs_s"] / results["1"]["docs_s"])
