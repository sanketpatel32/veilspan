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

from corpus import DATA, DIRECT, clean_texts, load
from metrics import delta_ci, score, timing

HERE = Path(__file__).resolve().parent
SYSTEMS = ["stable", "balanced", "presidio", "high_recall", "scrubadub", "structured"]


def run_worker(python, system, texts):
    run = subprocess.run(
        [python, "-I", str(HERE / "worker.py"), system],
        input=json.dumps(texts).encode(),
        stdout=subprocess.PIPE,
        check=True,
    )
    return json.loads(run.stdout)


def compare(baseline, smoke):
    rows, texts, metadata, sets = {}, {}, {}, {}
    for name, (repo, revision, checksum) in DATA.items():
        groups, selection = load(name, smoke=smoke)
        metadata[name] = dict(
            repo=repo, revision=revision, sha256=checksum, **selection
        )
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
    texts["clean"] = clean_texts()
    systems = {}
    document_counts = {}
    timing_runs = defaultdict(list)
    checks = {}
    passes = 1 if smoke else 3
    report = {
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
        offset = run * 2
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
                digest = hashlib.sha256(
                    json.dumps([sorted(s) for s in spans]).encode()
                ).digest()
                if checks.setdefault(pair, digest) != digest:
                    raise RuntimeError(f"Non-repeatable spans in {key} for {system}")
                if key == "clean":
                    info["clean_changed"] = sum(bool(s) for s in spans)
                    continue
                timing_runs[pair].append(raw["ns"])
                if run == 0:
                    stats, doc_counts = score(rows[key], spans)
                    sets[key]["results"][system] = stats
                    document_counts[pair] = doc_counts
                    print(
                        f"  {key}: coverage {stats['full_recall']:.1%}, F1 {stats['f1']:.1%}, extra {stats['extra_rate']:.2%}",
                        flush=True,
                    )
    for system, info in systems.items():
        info["first_ms"] = median(info["first_ms_by_run"])
        info["resident_mib"] = median(info["resident_mib_by_run"])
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
        "--smoke",
        action="store_true",
        help="Check the first 30 rows only. Does not write a report.",
    )
    args = parser.parse_args()
    results = compare(args.baseline_python, args.smoke)
    if not args.smoke:
        output = HERE / "results-v0.2.0.json"
        output.write_text(
            json.dumps(results, indent=2, allow_nan=False) + "\n", encoding="utf-8"
        )
