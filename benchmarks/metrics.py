"""Detector-neutral span and character accounting for the Veilspan comparison."""

from collections import Counter
from math import ceil
from statistics import median

import numpy as np
from corpus import DIRECT


def normalize(spans):
    """Treat a union of overlapping spans as one replacement; keep adjacency."""
    merged = []
    for start, end in sorted(spans):
        if merged and start < merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return set(merged)


def ratio(a, b):
    return a / b if b else 0.0


def score(rows, detections):
    total = Counter()
    types = {}
    per_doc = []
    for (text, gold), matches in zip(rows, detections, strict=True):
        raw = {tuple(s) for s in matches}
        if not all(0 <= a < b <= len(text) for a, b in raw | gold.keys()):
            raise ValueError("Invalid span boundaries")
        predicted = normalize(raw)
        masked = {i for a, b in predicted for i in range(a, b)}
        sensitive = {i for a, b in gold for i in range(a, b)}
        total["gold"] += len(gold)
        total["predicted"] += len(predicted)
        total["exact"] += len(predicted & gold.keys())
        total["raw_predicted"] += len(raw)
        total["raw_exact"] += len(raw & gold.keys())
        total["extra_chars"] += len(masked - sensitive)
        total["other_chars"] += len(text) - len(sensitive)
        total["sensitive_chars"] += len(sensitive)
        total["exposed_chars"] += len(sensitive - masked)
        total["positive_docs"] += bool(gold)
        total["leak_docs"] += bool(sensitive - masked)
        n_full = 0
        for (a, b), label in gold.items():
            bucket = types.setdefault(label, Counter(gold=0, covered=0, partial=0))
            bucket["gold"] += 1
            full = masked.issuperset(range(a, b))
            n_full += full
            bucket["covered"] += full
            total["direct_gold"] += label in DIRECT
            total["direct_covered"] += label in DIRECT and full
            if not full and not masked.isdisjoint(range(a, b)):
                total["partial"] += 1
                bucket["partial"] += 1
        total["fully_covered"] += n_full
        per_doc.append(
            (len(gold), n_full, len(predicted), len(predicted & gold.keys()))
        )
    tp, n, m = total["exact"], total["gold"], total["predicted"]
    stats = dict(
        total,
        precision=ratio(tp, m),
        recall=ratio(tp, n),
        f1=ratio(2 * tp, n + m),
        raw_f1=ratio(2 * total["raw_exact"], n + total["raw_predicted"]),
        full_recall=ratio(total["fully_covered"], n),
        partial=total["partial"],
        missed=n - total["fully_covered"] - total["partial"],
        direct_recall=ratio(total["direct_covered"], total["direct_gold"]),
        leak_rate=ratio(total["leak_docs"], total["positive_docs"]),
        exposed_rate=ratio(total["exposed_chars"], total["sensitive_chars"]),
        extra_rate=ratio(total["extra_chars"], total["other_chars"]),
        by_type=dict(sorted(types.items())),
    )
    return stats, np.array(per_doc)


def delta_ci(baseline, comparison):
    """Paired document bootstrap for the change in fully covered annotations."""
    if not np.array_equal(baseline[:, 0], comparison[:, 0]):
        raise ValueError("Mismatched document populations")
    rng = np.random.default_rng(20261226)
    samples = rng.integers(0, len(comparison), size=(2000, len(comparison)))
    denom = comparison[:, 0][samples].sum(axis=1)
    diffs = comparison[:, 1] - baseline[:, 1]
    delta = diffs[samples].sum(axis=1) / denom
    return np.quantile(delta, [0.025, 0.975]).tolist()


def f1_intervals(counts, sets, systems):
    """Paired bootstrap with the same number of documents from each source."""
    rng = np.random.default_rng(20261226)
    # Score counts rather than averaging F1 percentages over documents.
    totals = np.zeros((2000, len(systems), 2), dtype=np.int64)
    for key in sets:
        per_system = []
        for system in systems:
            gold, _, predicted, exact = counts[key, system].T
            per_system.append(np.stack((2 * exact, gold + predicted), axis=1))
        values = np.stack(per_system, axis=1)
        for start in range(0, len(totals), 50):
            sample = rng.integers(0, len(values), size=(50, len(values)))
            totals[start : start + 50] += values[sample].sum(axis=1)
    scores = totals[:, :, 0] / totals[:, :, 1]
    baseline = scores[:, list(systems).index("stable")]
    return {
        system: {
            "f1_ci": np.quantile(scores[:, i], [0.025, 0.975]).tolist(),
            "delta_vs_stable_ci": np.quantile(
                scores[:, i] - baseline, [0.025, 0.975]
            ).tolist(),
        }
        for i, system in enumerate(systems)
    }


def timing(passes, characters):
    flat = sorted(ns / 1e6 for p in passes for ns in p)
    rates = [len(p) * 1e9 / sum(p) for p in passes]
    return {
        "median_ms": median(flat),
        "p95_ms": flat[ceil(0.95 * len(flat)) - 1],
        "p99_ms": flat[ceil(0.99 * len(flat)) - 1],
        "docs_s": median(rates),
        "chars_s": median(characters * 1e9 / sum(p) for p in passes),
        "docs_s_by_run": rates,
    }
