"""Measure reuse on repeated documents separately from single-document results."""

import json
from pathlib import Path
from statistics import median
from time import perf_counter_ns

import pyarrow.parquet as pq
from compare import release_digest
from corpus import dataset_path

from veilspan import Redact


def measure():
    digest = release_digest()
    texts = next(
        pq.ParquetFile(dataset_path("gretel")).iter_batches(100, columns=["text"])
    )["text"].to_pylist()
    if len(set(texts)) != 100:
        raise ValueError("This workload requires 100 distinct seed documents")
    results = []
    with Redact() as client:
        for text in texts[:10]:
            client.redaction(text)
        for unique in [100, 50, 25]:
            workload = texts[:unique] * (100 // unique)
            durations = {"sequential": [], "batch": []}
            # Balance which method goes first even on a busy host.
            for trial in range(6):
                outputs = {}
                order = list(durations)
                if trial % 2:
                    order.reverse()
                for name in order:
                    start = perf_counter_ns()
                    if name == "sequential":
                        outputs[name] = [client.redaction(text) for text in workload]
                    else:
                        outputs[name] = client.redact_many(workload)
                    durations[name].append((perf_counter_ns() - start) / 1e6)
                if outputs["sequential"] != outputs["batch"]:
                    raise RuntimeError("Batch output differs from individual requests")
            results.append(
                {
                    "release_wheel_sha256": digest,
                    "documents": len(workload),
                    "unique": unique,
                    "elapsed_ms": durations,
                    "speedup": median(durations["sequential"])
                    / median(durations["batch"]),
                }
            )
    return results


if __name__ == "__main__":
    result = measure()
    Path(__file__).with_name("batch-v0.2.0.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(result)
