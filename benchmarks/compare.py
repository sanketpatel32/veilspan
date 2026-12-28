"""Run the current package and the published baseline in separate Python processes."""

import argparse
import hashlib
import json
import platform
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import median
from zipfile import ZipFile

from corpus import DATA, DIRECT, clean_texts, load
from expanded import panels as expanded_panels
from metrics import delta_ci, f1_intervals, score, timing

HERE = Path(__file__).resolve().parent
SYSTEMS = ["stable", "balanced", "presidio", "high_recall", "scrubadub", "structured"]
# In the full study, every system occupies each place in the order once.
RUN_OFFSETS = (0, 2, 4, 1, 3, 5)
RELEASE_SHA256 = "ebe31139a61966973944ba8f9748740598dcf6dca1102a2e65759168a23ba326"


def release_digest():
    """Check the installed code and metadata against the published PyPI wheel."""
    import veilspan

    wheel = HERE.parent / "try/vendor/veilspan-0.3.0-py3-none-any.whl"
    digest = hashlib.sha256(wheel.read_bytes()).hexdigest()
    if digest != RELEASE_SHA256:
        raise ValueError("Expected the published Veilspan 0.3.0 wheel")
    base = Path(veilspan.__file__).resolve().parent.parent
    with ZipFile(wheel) as archive:
        for name in archive.namelist():
            if name.endswith((".py", "/METADATA")) and (
                not (base / name).is_file()
                or archive.read(name) != (base / name).read_bytes()
            ):
                raise ValueError("Install veilspan==0.3.0 from PyPI before timing")
    return digest


def run_worker(python, system, texts):
    run = subprocess.run(
        [python, "-I", str(HERE / "worker.py"), system],
        input=json.dumps(texts).encode(),
        stdout=subprocess.PIPE,
        check=True,
    )
    return json.loads(run.stdout)


def initial_panels(smoke):
    for name, (repo, revision, checksum) in DATA.items():
        groups, selection = load(name, smoke=smoke)
        yield (
            name,
            dict(repo=repo, revision=revision, sha256=checksum, **selection),
            groups,
        )


def compare(baseline, smoke, expanded=False):
    wheel_sha256 = release_digest()
    rows, texts, metadata, sets = {}, {}, {}, {}
    panels = expanded_panels if expanded else initial_panels
    for name, source, groups in panels(smoke):
        metadata[name] = source
        for split, examples in groups.items():
            key = f"{name}_{split}"
            rows[key] = examples
            texts[key] = [t for t, _ in examples]
            sets[key] = {
                "documents": len(examples),
                "characters": sum(map(len, texts[key])),
                "gold": sum(len(g) for _, g in examples),
                "results": {},
            }
            print(f"{key}: {len(examples):,} documents", flush=True)
    texts["clean"] = clean_texts()
    systems = {}
    document_counts = {}
    timing_runs = defaultdict(list)
    checks = {}
    passes = 1 if smoke else len(RUN_OFFSETS) if expanded else 3
    report = {
        "release_wheel_sha256": wheel_sha256,
        "scope": "single document to masked string, warm Python clients",
        "started_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "system": platform.system(),
        "arch": platform.machine(),
        "cpu": platform.processor(),
        "datasets": metadata,
        "passes": passes,
        "direct_categories": sorted(DIRECT),
        "systems": systems,
        "sets": sets,
        "clean_documents": len(texts["clean"]),
    }
    for run in range(passes):
        offset = RUN_OFFSETS[run]
        for system in SYSTEMS[offset:] + SYSTEMS[:offset]:
            print(f"Run {run + 1}/{passes} · {system}", flush=True)
            data = run_worker(
                baseline if system == "stable" else sys.executable, system, texts
            )
            info = systems.setdefault(
                system,
                {
                    "versions": data["versions"],
                    "first_ms_by_run": [],
                    "resident_mib_by_run": [],
                    "round_trip_checked": system not in {"presidio", "scrubadub"},
                },
            )
            if data["versions"] != info["versions"]:
                raise RuntimeError("Package versions changed during the benchmark")
            info["first_ms_by_run"].append(data["first_ms"])
            info["resident_mib_by_run"].append(data["resident_mib"])
            for key, raw in data["sets"].items():
                # Keep no per-document model outputs. Abort if a later pass differs.
                pair = key, system
                spans = raw["spans"]
                span_digest = hashlib.sha256(
                    json.dumps([sorted(s) for s in spans]).encode()
                ).digest()
                digest = span_digest, raw["outputs"]
                if checks.setdefault(pair, digest) != digest:
                    raise RuntimeError(f"Non-repeatable results in {key} for {system}")
                if key == "clean":
                    info["clean_changed"] = sum(bool(s) for s in spans)
                    continue
                timing_runs[pair].append(raw["ns"])
                if run == 0:
                    stats, doc_counts = score(rows[key], spans)
                    stats["unlabeled_changed"] = sum(
                        not gold and bool(matches)
                        for (_, gold), matches in zip(rows[key], spans, strict=True)
                    )
                    sets[key]["results"][system] = stats
                    document_counts[pair] = doc_counts
                    print(
                        f"  {key}: coverage {stats['full_recall']:.1%}, F1 {stats['f1']:.1%}, extra {stats['extra_rate']:.2%}",
                        flush=True,
                    )
    report["pooled_timing"] = {}
    if expanded:
        report["pooled_uncertainty"] = f1_intervals(document_counts, sets, systems)
    for system, info in systems.items():
        info["first_ms"] = median(info["first_ms_by_run"])
        info["resident_mib"] = median(info["resident_mib_by_run"])
        for split in sorted({key.rsplit("_", 1)[1] for key in sets}):
            keys = [key for key in sets if key.endswith("_" + split)]
            pooled = report["pooled_timing"]
            if not expanded:
                pooled = pooled.setdefault(split, {})
            # Percentiles must use all single-document latencies. Averaging
            # p95s across datasets does not recover the combined p95.
            pooled[system] = timing(
                [
                    [ns for key in keys for ns in timing_runs[key, system][run]]
                    for run in range(passes)
                ],
                sum(sets[key]["characters"] for key in keys),
            )
        for key, panel in sets.items():
            stats = panel["results"][system]
            stats.update(timing(timing_runs[key, system], panel["characters"]))
            if system != "stable":
                stats["coverage_delta_ci"] = delta_ci(
                    document_counts[key, "stable"], document_counts[key, system]
                )
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-python", required=True, type=Path)
    parser.add_argument(
        "--expanded",
        action="store_true",
        help="Run the separate six-corpus evaluation.",
    )
    parser.add_argument(
        "--smoke",
        action="store_true",
        help="Check the first 30 rows only. Does not write a report.",
    )
    args = parser.parse_args()
    results = compare(args.baseline_python, args.smoke, args.expanded)
    if not args.smoke:
        output = HERE / (
            "results-expanded-v0.3.0.json" if args.expanded else "results-v0.3.0.json"
        )
        output.write_text(
            json.dumps(results, indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
