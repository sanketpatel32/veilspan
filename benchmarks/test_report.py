"""Check the published aggregates without downloading documents or running models."""

import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def test_stable_comparability():
    old = read("results.json")["results"]
    report = read("results-v0.2.0.json")
    assert report["systems"]["stable"]["versions"]["veilspan"] == "0.1.0"
    assert report["systems"]["balanced"]["versions"]["veilspan"] == "0.2.0"
    for corpus, original in old.items():
        current = report["sets"][f"{corpus}_original"]["results"]["stable"]
        for key in ("gold", "predicted", "exact", "fully_covered", "extra_chars"):
            assert current[key] == original["Veilspan"][key]


def test_report_accounting():
    report = read("results-v0.2.0.json")
    assert sum(panel["documents"] for panel in report["sets"].values()) == 3000
    assert len(report["systems"]) == 6
    assert report["passes"] == 3
    for key, panel in report["sets"].items():
        assert panel["documents"] == (500 if key.endswith("_original") else 1000)
        assert panel["results"].keys() == report["systems"].keys()
        for stats in panel["results"].values():
            assert (
                stats["gold"]
                == panel["gold"]
                == sum(x["gold"] for x in stats["by_type"].values())
            )
            assert stats["fully_covered"] == sum(
                x["covered"] for x in stats["by_type"].values()
            )
            assert (
                stats["partial"] + stats["fully_covered"] + stats["missed"]
                == stats["gold"]
            )
            assert (
                stats["sensitive_chars"] + stats["other_chars"] == panel["characters"]
            )
            assert stats["leak_docs"] <= stats["positive_docs"] <= panel["documents"]
            assert 0 < stats["median_ms"] <= stats["p95_ms"] <= stats["p99_ms"]
            assert stats["chars_s"] == pytest.approx(
                stats["docs_s"] * panel["characters"] / panel["documents"]
            )
            assert len(stats["docs_s_by_run"]) == report["passes"]
            for metric in (
                "f1",
                "precision",
                "recall",
                "direct_recall",
                "full_recall",
                "leak_rate",
                "extra_rate",
                "exposed_rate",
            ):
                assert 0 <= stats[metric] <= 1
