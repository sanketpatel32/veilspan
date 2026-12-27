"""Write one spreadsheet row per configuration and workload from the expanded JSON."""

import csv
import json
from pathlib import Path

SOURCE = Path(__file__).with_name("results-expanded-v0.2.0.json")
NAMES = {
    "stable": "Veilspan 0.1.0",
    "balanced": "Veilspan Balanced 0.2.0",
    "high_recall": "Veilspan High Recall 0.2.0",
    "structured": "Veilspan Structured 0.2.0",
    "presidio": "Presidio + spaCy small",
    "scrubadub": "scrubadub",
}


def summary_rows(data):
    for dataset in ["all", *data["datasets"]]:
        panels = (
            list(data["sets"].values())
            if dataset == "all"
            else [data["sets"][dataset + "_expanded"]]
        )
        documents = sum(panel["documents"] for panel in panels)
        rows = []
        for detector, system in data["systems"].items():
            results = [panel["results"][detector] for panel in panels]

            def total(metric, source=results):
                return sum(row[metric] for row in source)

            timing = data["pooled_timing"][detector] if dataset == "all" else results[0]
            exact = total("exact")
            sensitive = total("positive_docs")
            rows.append(
                {
                    "dataset": dataset,
                    "documents": documents,
                    "labeled_values": total("gold"),
                    "configuration": NAMES[detector],
                    "exact_f1": 2 * exact / (total("predicted") + total("gold")),
                    "precision": exact / total("predicted"),
                    "recall": exact / total("gold"),
                    "doc_miss_rate": total("leak_docs") / sensitive,
                    "exposed_rate": total("exposed_chars") / total("sensitive_chars"),
                    "extra_rate": total("extra_chars") / total("other_chars"),
                    "docs_without_labels": documents - sensitive,
                    "flagged_without_labels": total("unlabeled_changed"),
                    "docs_s": timing["docs_s"],
                    "min_docs_s": min(timing["docs_s_by_run"]),
                    "max_docs_s": max(timing["docs_s_by_run"]),
                    "chars_s": timing["chars_s"],
                    "median_ms": timing["median_ms"],
                    "p95_ms": timing["p95_ms"],
                    "p99_ms": timing["p99_ms"],
                    "first_ms": system["first_ms"],
                    "resident_mib": system["resident_mib"],
                    "system": detector,
                    "exact": exact,
                    "predicted": total("predicted"),
                    "full_recall": total("fully_covered") / total("gold"),
                    "fully_covered": total("fully_covered"),
                    "partial": total("partial"),
                    "missed": total("missed"),
                }
            )
        rows.sort(key=lambda item: item["exact_f1"], reverse=True)
        for row in rows:
            rank = 1 + sum(r["exact_f1"] > row["exact_f1"] for r in rows)
            yield {"rank_by_f1": rank, **row}


if __name__ == "__main__":
    records = list(summary_rows(json.loads(SOURCE.read_text(encoding="utf8"))))
    with SOURCE.with_suffix(".csv").open("w", newline="", encoding="utf8") as stream:
        writer = csv.DictWriter(
            stream, fieldnames=records[0].keys(), lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(records)
