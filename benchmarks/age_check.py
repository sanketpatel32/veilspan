"""Recheck the original age review on the release, preserving the manual review."""

import csv
import json
from pathlib import Path

from compare import release_digest
from corpus import load
from metrics import ratio, score

from veilspan import Label, Redact, RedactionOptions, redact_structured

REPORT = Path(__file__).with_name("age-review-v0.3.0.json")


def evaluate(rows, redact, options):
    spans = []
    predictions = exact = 0
    for text, gold in rows:
        result = redact(text, options)
        if result.restore(result.redacted_text) != text or any(
            text[item.start : item.end] != item.original for item in result
        ):
            raise RuntimeError("Restoration or offset mismatch")
        spans.append([item.span for item in result])
        ages = {item.span for item in result if item.label == Label.AGE}
        predictions += len(ages)
        exact += sum(gold.get(pair) == "age" for pair in ages)
    counts = score(rows, spans)[0]["by_type"]["age"]
    labels = counts["gold"]
    return {
        "age_annotations": labels,
        "fully_hidden": counts["covered"],
        "missed": labels - counts["covered"],
        "exact_age": exact,
        "age_predictions": predictions,
        "unmatched_age_predictions": predictions - exact,
        "age_precision": ratio(exact, predictions),
        "age_recall": exact / labels,
        "age_f1": 2 * exact / (labels + predictions),
    }


def main():
    previous = REPORT.with_name("age-review-v0.2.0.json")
    data = json.loads(previous.read_text(encoding="utf8"))
    sample = data["sample"]
    groups, selection = load("nemotron", fresh=sample["count"], fresh_start=7000)
    if selection["row_index_sha256"] != sample["row_index_sha256"]:
        raise ValueError("Age review sample changed")
    data["wheel_sha256"]["release"] = release_digest()
    data["scope"] = (
        "The same 5,000 Nemotron documents informed rule changes. The historical "
        "targeted check used 18 documents. The release and release_statistics "
        "rows use all 5,000, with include_age_statistics off and on respectively."
    )
    with Redact() as client:
        for mode, detect in (
            ("balanced", client.redaction),
            ("structured", redact_structured),
        ):
            for name, enabled in (("release", False), ("release_statistics", True)):
                print(mode, name, flush=True)
                options = RedactionOptions(include_age_statistics=enabled)
                data["runs"][mode][name] = evaluate(groups["expanded"], detect, options)
    REPORT.write_text(json.dumps(data, indent=2) + "\n", encoding="utf8", newline="\n")
    fields = data["runs"]["balanced"]["before"].keys()
    with REPORT.with_suffix(".csv").open("w", encoding="utf8", newline="") as output:
        writer = csv.DictWriter(output, ["mode", "build", *fields], lineterminator="\n")
        writer.writeheader()
        for mode, runs in data["runs"].items():
            for build, values in runs.items():
                writer.writerow({"mode": mode, "build": build, **values})


if __name__ == "__main__":
    main()
