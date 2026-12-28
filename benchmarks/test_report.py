"""Check the published aggregates without downloading documents or running models."""

import json
import sys
from pathlib import Path
from statistics import median
from types import SimpleNamespace

import pytest
import worker
from compare import RELEASE_SHA256

HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


@pytest.mark.parametrize("engine", ["native", "portable"])
def test_candidate_scores_and_timings(engine):
    data = read("candidate-0.3.0rc5.json")[engine]
    assert data["portable"] == (engine == "portable")
    assert data["outputs_equal"]
    assert data["weights"] == {"elapsed_ms": 0.4, "cpu_ms": 0.3, "peak_mib": 0.3}
    assert len(data["documents_per_pass"]) == 13
    assert data["wheel_sha256"].keys() == data["medians"].keys()
    for filename, rows in data["medians"].items():
        assert rows.keys() == data["documents_per_pass"].keys()
        scores = []
        for name, row in rows.items():
            samples = data["samples"][filename][name]
            assert len(samples) == data["rounds"] == 8
            score = 0.0
            for metric, weight in data["weights"].items():
                assert row[metric] == median(s[metric] for s in samples)
                best = min(other[name][metric] for other in data["medians"].values())
                score += 100 * weight * best / row[metric]
            assert row["score"] == pytest.approx(score)
            scores.append(score)
        assert data["scores"][filename] == pytest.approx(sum(scores) / len(scores))


def test_repeated_records_compare_the_same_number_of_inputs():
    results = read("batch-v0.3.0.json")
    assert [row["unique"] for row in results] == [100, 50, 25]
    for row in results:
        assert row["release_wheel_sha256"] == RELEASE_SHA256
        assert row["documents"] == 100
        times = row["elapsed_ms"]
        assert set(times) == {"sequential", "batch"}
        assert all(len(run) == 6 and min(run) > 0 for run in times.values())
        assert row["speedup"] == pytest.approx(
            median(times["sequential"]) / median(times["batch"])
        )


def test_presidio_returns_anonymized_text_before_positions_are_scored(monkeypatch):
    matches = [SimpleNamespace(start=0, end=3)]
    analyzer = SimpleNamespace(analyze=lambda text, language: matches)
    monkeypatch.setattr(worker, "presidio_engine", lambda: analyzer)
    monkeypatch.setattr(worker, "version", lambda _: "test")

    class Anonymizer:
        def anonymize(self, text, analyzer_results):
            assert text == "Kim arrived" and analyzer_results is matches
            return SimpleNamespace(text="<PERSON> arrived")

    monkeypatch.setitem(
        sys.modules, "presidio_anonymizer", SimpleNamespace(AnonymizerEngine=Anonymizer)
    )
    redact, offsets = worker.load_redactor("presidio", None, {})
    masked, result = redact("Kim arrived")
    assert masked == "<PERSON> arrived"
    assert offsets("Kim arrived", result) == [(0, 3)]


def test_scrubadub_clean_and_untimed_offset_call(monkeypatch):
    calls = []

    class Scrubber:
        def clean(self, text):
            calls.append("clean")
            return "{{EMAIL}}"

        def iter_filth(self, text):
            calls.append("offsets")
            return [SimpleNamespace(beg=0, end=len(text))]

    monkeypatch.setitem(sys.modules, "scrubadub", SimpleNamespace(Scrubber=Scrubber))
    monkeypatch.setattr(worker, "version", lambda _: "test")
    redact, offsets = worker.load_redactor("scrubadub", None, {})
    masked, result = redact("a@b.co")
    assert masked == "{{EMAIL}}" and calls == ["clean"]
    assert offsets("a@b.co", result) == [(0, 6)]
    assert calls == ["clean", "offsets"]


@pytest.mark.parametrize(
    "name", ["results-v0.3.0.json", "results-expanded-v0.3.0.json"]
)
def test_same_release_and_timed_boundary(name):
    report = read(name)
    short = read("short-text-v0.3.0.json")
    assert (
        report["scope"]
        == short["scope"]
        == "single document to masked string, warm Python clients"
    )
    assert (
        report["release_wheel_sha256"]
        == short["release_wheel_sha256"]
        == RELEASE_SHA256
    )
    for system, info in report["systems"].items():
        assert info["versions"] == short["results"][system]["versions"]
        assert info["round_trip_checked"] == (system not in {"presidio", "scrubadub"})


def test_stable_comparability():
    old = read("results.json")["results"]
    report = read("results-v0.3.0.json")
    assert report["systems"]["stable"]["versions"]["veilspan"] == "0.1.0"
    assert report["systems"]["balanced"]["versions"]["veilspan"] == "0.3.0"
    for corpus, original in old.items():
        current = report["sets"][f"{corpus}_original"]["results"]["stable"]
        for key in ("gold", "predicted", "exact", "fully_covered", "extra_chars"):
            assert current[key] == original["Veilspan"][key]


def test_report_accounting():
    report = read("results-v0.3.0.json")
    assert sum(panel["documents"] for panel in report["sets"].values()) == 3000
    assert len(report["systems"]) == 6
    assert report["passes"] == 3
    for split in ("heldout", "original"):
        panels = [v for k, v in report["sets"].items() if k.endswith("_" + split)]
        for system, timing in report["pooled_timing"][split].items():
            assert 0 < timing["median_ms"] <= timing["p95_ms"] <= timing["p99_ms"]
            for i, rate in enumerate(timing["docs_s_by_run"]):
                seconds = sum(
                    p["documents"] / p["results"][system]["docs_s_by_run"][i]
                    for p in panels
                )
                assert rate == pytest.approx(
                    sum(p["documents"] for p in panels) / seconds
                )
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
