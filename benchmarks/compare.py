"""Reproduce the two pinned test-set comparisons. Writes aggregate statistics only."""

from __future__ import annotations

import ast
import hashlib
import json
import platform
import sys
import time
import urllib.request
from collections import Counter
from importlib.metadata import version
from math import ceil
from pathlib import Path
from statistics import median

import pyarrow.parquet as pq
import scrubadub
from presidio_analyzer import AnalyzerEngine
from presidio_analyzer.nlp_engine import NlpEngineProvider

from veilspan import Redact

DATA = {
    "gretel": (
        "gretelai/gretel-pii-masking-en-v1",
        "e06eb1499ca8d54470f085021cd8e54f9efac7fd",
        "c89a6bffa838edb0f2fc6686bf35da4930944519ac97308b0b6e32298594b5b1",
    ),
    "nemotron": (
        "nvidia/Nemotron-PII",
        "b70ffaf5ff39e079776134c5bf4381f00a9fd1ed",
        "1a4b0512ecb5370f0992d29d0f9c07351e6de13f0d7ea33bb18cecb984780247",
    ),
}
COUNT = 500


def load(name):
    repo, rev, checksum = DATA[name]
    path = Path(".cache") / f"{name}.parquet"
    path.parent.mkdir(exist_ok=True)
    if not path.exists():
        url = f"https://huggingface.co/datasets/{repo}/resolve/{rev}/data/test-00000-of-00001.parquet"
        urllib.request.urlretrieve(url, path)
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != checksum:
            raise ValueError(f"Checksum mismatch: {path}")
    key = "entities" if name == "gretel" else "spans"
    batch = next(pq.ParquetFile(path).iter_batches(COUNT, columns=["text", key]))
    assert len(batch) == COUNT
    for row in batch.to_pylist():
        text = row["text"]
        gold = {}
        for item in ast.literal_eval(row[key]):
            if name == "gretel":
                value = str(item["entity"])
                assert text.count(value) == 1
                start = text.index(value)
                end = start + len(value)
                label = item["types"][0]
            else:
                start, end, label = item["start"], item["end"], item["label"]
                assert text[start:end].casefold() == str(item["text"]).casefold()
            gold[start, end] = label
        yield text, gold


def score(rows, detect):
    times = []
    total = Counter()
    labels = Counter()
    covered = Counter()
    for text, _ in rows[:10]:
        detect(text)
    for text, gold in rows:
        before = time.perf_counter_ns()
        predictions = detect(text)
        times.append((time.perf_counter_ns() - before) / 1e6)
        assert all(0 <= a < b <= len(text) for a, b in predictions | gold.keys())
        total["gold"] += len(gold)
        total["predicted"] += len(predictions)
        total["exact"] += len(predictions & gold.keys())
        masked = {pos for a, b in predictions for pos in range(a, b)}
        sensitive = {pos for a, b in gold for pos in range(a, b)}
        total["extra_chars"] += len(masked - sensitive)
        total["other_chars"] += len(text) - len(sensitive)
        for (a, b), label in gold.items():
            labels[label] += 1
            if masked.issuperset(range(a, b)):
                covered[label] += 1
    tp, n, m = total["exact"], total["gold"], total["predicted"]
    return dict(
        total,
        fully_covered=sum(covered.values()),
        precision=tp / m if m else 0,
        recall=tp / n,
        f1=2 * tp / (n + m),
        full_recall=sum(covered.values()) / n,
        extra_rate=total["extra_chars"] / total["other_chars"],
        median_ms=median(times),
        p95_ms=sorted(times)[ceil(0.95 * len(times)) - 1],
        by_type={k: {"covered": covered[k], "gold": labels[k]} for k in sorted(labels)},
    )


def main():
    engine = NlpEngineProvider(
        nlp_configuration={
            "nlp_engine_name": "spacy",
            "models": [{"lang_code": "en", "model_name": "en_core_web_sm"}],
        }
    ).create_engine()
    analyzer = AnalyzerEngine(nlp_engine=engine)
    scrubber = scrubadub.Scrubber()
    report = {
        "python": sys.version.split()[0],
        "system": platform.system(),
        "arch": platform.machine(),
        "versions": {
            p: version(p)
            for p in (
                "veilspan",
                "scrubadub",
                "presidio-analyzer",
                "spacy",
                "en-core-web-sm",
                "pyarrow",
            )
        },
        "documents_per_dataset": COUNT,
        "results": {},
    }
    with Redact() as client:
        report["cli"] = client.cli_version
        methods = {
            "Veilspan": lambda s: {i.span for i in client.redaction(s)},
            "Presidio": lambda s: {
                (i.start, i.end) for i in analyzer.analyze(text=s, language="en")
            },
            "scrubadub": lambda s: {(i.beg, i.end) for i in scrubber.iter_filth(s)},
        }
        for dataset in DATA:
            rows = list(load(dataset))
            report["results"][dataset] = {}
            for name, method in methods.items():
                stats = score(rows, method)
                report["results"][dataset][name] = stats
                print(
                    dataset,
                    name,
                    {k: round(v, 5) for k, v in stats.items() if k != "by_type"},
                    flush=True,
                )
    Path(__file__).with_name("results.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
