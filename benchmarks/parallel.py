"""Measure Balanced client reuse and parallelism on the same short messages."""

import csv
import io
import json
import sys
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from statistics import median
from time import perf_counter_ns
from unittest.mock import patch

import psutil
from compare import release_digest
from short_text import WARMUP, inputs

from veilspan import Redact

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "examples"))
from batch_csv import mask_csv, redact_fields
from parallel_batch import balanced_pool


@contextmanager
def batcher(workers):
    if workers == 1:
        with Redact() as client:
            yield client.redact_many
    else:
        with balanced_pool(workers) as batch:
            yield batch


def profile_wait(texts):
    """Separate diagnostic. Measure time blocked on the two CLI pipe tasks."""
    with Redact() as client:
        client.redact_many(texts[:WARMUP])
        wait = client._wait_for_cli
        blocked = 0

        def timed_wait(task, deadline):
            nonlocal blocked
            start = perf_counter_ns()
            result = wait(task, deadline)
            blocked += perf_counter_ns() - start
            return result

        with patch.object(client, "_wait_for_cli", timed_wait):
            start = perf_counter_ns()
            reference = client.redact_many(texts)
            elapsed = perf_counter_ns() - start
        return reference, {
            "cli": client.cli_version,
            "elapsed_ms": elapsed / 1e6,
            "blocked_ms": blocked / 1e6,
        }


def measure_csv(texts, reference):
    """Include process startup and shutdown for both CSV workflows."""
    source = io.StringIO(newline="")
    writer = csv.writer(source)
    writer.writerow(["message"])
    writer.writerows([text] for text in texts)
    expected = [["message"], *[[r.redacted_text] for r in reference]]
    durations = {"per_row_ms": [], "per_file_ms": []}
    for trial in range(3):
        for name in reversed(durations) if trial % 2 else durations:
            source.seek(0)
            output = io.StringIO(newline="")
            start = perf_counter_ns()
            if name == "per_file_ms":
                mask_csv(source, output, balanced=True)
            else:
                writer = csv.writer(output, lineterminator="\n")
                writer.writerow(["message"])
                for row in csv.DictReader(source):
                    with Redact() as client:
                        writer.writerow(
                            [client.redaction(row["message"]).redacted_text]
                        )
            durations[name].append((perf_counter_ns() - start) / 1e6)
            output.seek(0)
            if list(csv.reader(output)) != expected:
                raise RuntimeError("CSV output differs from sequential Balanced")
    return durations


def measure_fields(rows):
    """Compare warm batch calls on the individual values, separate from prose."""
    fields = [text[a:b] for text, gold in rows for a, b in sorted(gold)]
    elapsed = {"balanced": [], "whole_field": []}
    calls = {}
    with Redact() as client:
        reference = client.redact_many(fields)
        if any(
            r.restore(r.redacted_text) != t
            for r, t in zip(reference, fields, strict=True)
        ):
            raise RuntimeError("Field restoration mismatch")
        for trial in range(4):
            for name in reversed(elapsed) if trial % 2 else elapsed:
                # In the pinned release each model request increments this counter.
                before = client._id
                start = perf_counter_ns()
                results = (
                    client.redact_many(fields)
                    if name == "balanced"
                    else redact_fields(client, fields)
                )
                elapsed[name].append((perf_counter_ns() - start) / 1e6)
                count = client._id - before
                if calls.setdefault(name, count) != count or results != reference:
                    raise RuntimeError("Field result or request count changed")
    return {
        "values": len(fields),
        "unique": len(set(fields)),
        "model_calls": calls,
        "elapsed_ms": elapsed,
    }


def measure():
    digest = release_digest()
    rows, sources = inputs()
    texts = [text for text, _ in rows]
    if len(set(texts)) != len(texts):
        raise ValueError("Parallel comparison requires distinct messages")
    reference, wait = profile_wait(texts)
    if any(
        r.restore(r.redacted_text) != t for t, r in zip(texts, reference, strict=True)
    ):
        raise RuntimeError("Restoration mismatch")

    workers = [1, 2, 4]
    results = {n: {"elapsed_ms": [], "model_rss_mib": []} for n in workers}
    for i in range(len(workers)):
        for n in workers[i:] + workers[:i]:
            print(f"Pass {i + 1}, {n} Balanced client(s)", flush=True)
            with batcher(n) as batch:
                batch(texts[:WARMUP])
                processes = psutil.Process().children(recursive=True)
                results[n]["model_rss_mib"].append(
                    sum(child.memory_info().rss for child in processes) / 2**20
                )
                start = perf_counter_ns()
                outputs = batch(texts)
                results[n]["elapsed_ms"].append((perf_counter_ns() - start) / 1e6)
                if outputs != reference:
                    raise RuntimeError("Batch output differs from sequential Balanced")
    baseline = median(results[1]["elapsed_ms"])
    for row in results.values():
        duration = median(row["elapsed_ms"])
        row["docs_s"] = len(texts) * 1000 / duration
        row["speedup"] = baseline / duration
    print("Checking client reuse across the CSV", flush=True)
    csv_elapsed = measure_csv(texts, reference)
    print("Checking standalone values against Balanced", flush=True)
    fields = measure_fields(rows)
    return {
        "measured_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "release_wheel_sha256": digest,
        "documents": len(texts),
        "sources": sources,
        "warmup_documents": WARMUP,
        "separate_wait_probe": wait,
        "csv_elapsed": csv_elapsed,
        "fields": fields,
        "results_by_client_count": results,
    }


if __name__ == "__main__":
    (HERE / "parallel-v0.2.0.json").write_text(
        json.dumps(measure(), indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
