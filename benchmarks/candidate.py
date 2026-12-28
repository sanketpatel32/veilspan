"""Score the installed structured rules without saving documents or detections."""

import argparse
import json

from corpus import clean_texts, load
from expanded import panels
from metrics import score

import veilspan


def evaluate(rows):
    spans = []
    for text, _ in rows:
        result = veilspan.redact_structured(text)
        if (
            result.restore(result.redacted_text) != text
            or result.redacted_text != veilspan.redact_text(text)
            or any(text[i.start : i.end] != i.original for i in result)
        ):
            raise RuntimeError("Mask, offsets or restoration disagree")
        spans.append([i.span for i in result])
    stats, _ = score(rows, spans)
    keys = (
        "gold",
        "exact",
        "predicted",
        "fully_covered",
        "precision",
        "recall",
        "f1",
        "exposed_chars",
        "sensitive_chars",
        "exposed_rate",
        "extra_chars",
        "other_chars",
        "extra_rate",
    )
    return {"documents": len(rows), **{k: stats[k] for k in keys}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--additional",
        action="store_true",
        help="Also check the next 2,000 Nemotron candidates after the six panels.",
    )
    args = parser.parse_args()
    rows = [row for _, _, groups in panels() for row in groups["expanded"]]
    controls = clean_texts()
    report = {
        "version": veilspan.__version__,
        "development": evaluate(rows),
        "clean_controls": len(controls),
        "clean_hits": sum(bool(veilspan.redact_structured(t)) for t in controls),
    }
    if args.additional:
        groups, selection = load(
            "nemotron", fresh=2000, fresh_start=7000, exclude={t for t, _ in rows}
        )
        report["additional"] = {**evaluate(groups["expanded"]), **selection}
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
