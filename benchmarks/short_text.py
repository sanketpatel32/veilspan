"""Small end-to-end benchmark. Only publish aggregate results, never documents."""

import argparse
import csv
import hashlib
import json
import platform
import subprocess
import sys
from contextlib import ExitStack
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from time import perf_counter_ns
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
PER_SOURCE = 20
PASSES = 3
WARMUP = 12
MIN_CHARS, MAX_CHARS = 40, 600


def records(path):
    if path.suffix == ".jsonl":
        with path.open(encoding="utf8") as stream:
            for line in stream:
                yield json.loads(line)
    else:
        import pyarrow.parquet as pq

        for batch in pq.ParquetFile(path).iter_batches(
            batch_size=64, use_threads=False
        ):
            yield from batch.to_pylist()


def inputs():
    """Take the first eligible messages in file order, without using predictions."""
    from corpus import DATA, annotations, dataset_path
    from expanded import SOURCES, parse

    groups, sources, seen = [], {}, set()
    for name, source in {**DATA, **SOURCES}.items():
        path = dataset_path(name, source[:3], *source[3:])
        group, selection = [], []
        for index, row in enumerate(records(path)):
            if name in SOURCES and row["language"] not in {"en", "en-IN", "English"}:
                continue
            if name == "mozilla" and (
                row["license"] != "project-generated"
                or any(s["label"] == "IGNORE" for s in row["spans"])
            ):
                continue
            text = row["generated_text" if name == "finance" else "text"]
            if not MIN_CHARS <= len(text) <= MAX_CHARS or text in seen:
                continue
            try:
                item = annotations(row, name) if name in DATA else parse(name, row)
            except ValueError as error:
                if str(error) not in {
                    "ambiguous_literal",
                    "duplicate_span",
                    "invalid_offset",
                }:
                    raise
                continue
            group.append(item)
            selection.append(index)
            seen.add(text)
            if len(group) == PER_SOURCE:
                break
        if len(group) != PER_SOURCE:
            raise ValueError(f"Too few eligible messages for {name}")
        sources[name] = {
            "revision": source[1],
            "row_index_sha256": hashlib.sha256(
                ",".join(map(str, selection)).encode()
            ).hexdigest(),
            "labels": sum(len(gold) for _, gold in group),
        }
        groups.append(group)
    return [row for batch in zip(*groups, strict=True) for row in batch], sources


def tools(system, stack, versions):
    """Return the native masking call and a separate, untimed span check."""
    from worker import load_detector, presidio_engine

    if system == "scrubadub":
        import scrubadub

        versions["scrubadub"] = version("scrubadub")
        scrubber = scrubadub.Scrubber()
        return scrubber.clean, lambda t: [
            (f.beg, f.end) for f in scrubber.iter_filth(t)
        ]

    if system == "presidio":
        from presidio_anonymizer import AnonymizerEngine

        for dist in (
            "presidio-analyzer",
            "presidio-anonymizer",
            "spacy",
            "en-core-web-sm",
        ):
            versions[dist] = version(dist)
        analyzer, anonymizer = presidio_engine(), AnonymizerEngine()

        def analyze(text):
            return analyzer.analyze(text=text, language="en")

        def redact(text):
            return anonymizer.anonymize(text=text, analyzer_results=analyze(text)).text

        return redact, lambda t: [(i.start, i.end) for i in analyze(t)]

    detect = load_detector(system, stack, versions)

    def verify(text):
        result = detect(text)
        if result.restore(result.redacted_text) != text:
            raise ValueError("Restoration mismatch")
        return [item.span for item in result]

    return lambda t: detect(t).redacted_text, verify


def measure(redact, texts):
    for text in texts[:WARMUP]:
        redact(text)
    passes, reference = [], None
    for _ in range(PASSES):
        durations, outputs = [], []
        for text in texts:
            start = perf_counter_ns()
            result = redact(text)
            durations.append(perf_counter_ns() - start)
            if not isinstance(result, str) or not result.strip():
                raise ValueError("Expected non-empty text")
            outputs.append(result)
        if reference is not None and outputs != reference:
            raise ValueError("Masking results changed between passes")
        reference = outputs
        passes.append(durations)
    return passes, sum(a != b for a, b in zip(texts, reference, strict=True))


def worker(system):
    texts = json.load(sys.stdin.buffer)
    versions = {"python": platform.python_version()}
    with ExitStack() as stack:
        redact, detect = tools(system, stack, versions)
        passes, changed = measure(redact, texts)
        spans = [detect(text) for text in texts]
    json.dump(
        {"passes": passes, "changed": changed, "spans": spans, "versions": versions},
        sys.stdout,
    )


def preview_digest():
    """Refuse stale environments even when the preview version is unchanged."""
    import veilspan

    wheel = HERE.parent / "try/vendor/veilspan-0.2.0-py3-none-any.whl"
    base = Path(veilspan.__file__).resolve().parent.parent
    with ZipFile(wheel) as archive:
        for file in archive.namelist():
            if (
                file.startswith("veilspan/")
                and file.endswith(".py")
                and archive.read(file) != (base / file).read_bytes()
            ):
                raise ValueError(
                    "Install the preview wheel from try/vendor before timing"
                )
    return hashlib.sha256(wheel.read_bytes()).hexdigest()


def compare(baseline):
    from compare import SYSTEMS
    from metrics import score, timing

    wheel_sha256 = preview_digest()
    rows, sources = inputs()
    texts = [text for text, _ in rows]
    characters = sum(map(len, texts))
    results = {}
    for system in SYSTEMS:
        python = baseline if system == "stable" else sys.executable
        print(f"Timing {system} on {len(rows)} messages", file=sys.stderr, flush=True)
        child = subprocess.run(
            [python, "-I", str(Path(__file__).resolve()), "--worker", system],
            input=json.dumps(texts).encode(),
            stdout=subprocess.PIPE,
            check=True,
        )
        data = json.loads(child.stdout)
        stats, _ = score(rows, data["spans"])
        results[system] = {
            "versions": data["versions"],
            **timing(data["passes"], characters),
            "changed_documents": data["changed"],
            **{
                k: stats[k] for k in ("exact", "predicted", "precision", "recall", "f1")
            },
        }
    return {
        "measured_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "platform": platform.system() + " " + platform.machine(),
        "processor": platform.processor(),
        "scope": "single document to masked string, warm Python clients",
        "preview_wheel_sha256": wheel_sha256,
        "sources": sources,
        "documents_per_source": PER_SOURCE,
        "documents": len(rows),
        "labels": sum(len(gold) for _, gold in rows),
        "characters": characters,
        "length_bounds": [MIN_CHARS, MAX_CHARS],
        "passes": PASSES,
        "warmup_documents": WARMUP,
        "results": results,
    }


def write_report(report, path):
    from summary import NAMES

    path.with_suffix(".json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n",
        encoding="utf8",
        newline="\n",
    )
    with path.with_suffix(".csv").open("w", encoding="utf8", newline="") as stream:
        fields = [
            "system",
            "configuration",
            "documents",
            "labels",
            "docs_s",
            "min_docs_s",
            "max_docs_s",
            "chars_s",
            "median_ms",
            "p95_ms",
            "p99_ms",
            "exact",
            "predicted",
            "precision",
            "recall",
            "f1",
        ]
        writer = csv.DictWriter(
            stream, fields, extrasaction="ignore", lineterminator="\n"
        )
        writer.writeheader()
        for system, scores in sorted(
            report["results"].items(), key=lambda item: -item[1]["docs_s"]
        ):
            writer.writerow(
                dict(
                    system=system,
                    configuration=NAMES[system],
                    documents=report["documents"],
                    labels=report["labels"],
                    min_docs_s=min(scores["docs_s_by_run"]),
                    max_docs_s=max(scores["docs_s_by_run"]),
                    **scores,
                )
            )


if __name__ == "__main__":
    # The isolated interpreter uses only the benchmark helpers and installed wheels.
    sys.path.insert(0, str(HERE))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", help=argparse.SUPPRESS)
    parser.add_argument("--baseline", type=Path, help="Interpreter with Veilspan 0.1.0")
    parser.add_argument("--output", type=Path, default=Path("short-text"))
    args = parser.parse_args()
    if args.worker:
        worker(args.worker)
    elif args.baseline:
        write_report(compare(args.baseline), args.output)
    else:
        parser.error("--baseline is required")
