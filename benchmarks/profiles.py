"""Paired checks on held-out documents containing industry-specific annotations."""

import json
from pathlib import Path

from compare import release_digest
from corpus import DATA, load
from metrics import score

from veilspan import Redact, RedactionOptions

FIELDS = {
    "healthcare": {"medical_record_number", "health_plan_beneficiary_number"},
    "finance": {
        "account_number",
        "bank_routing_number",
        "cvv",
        "pin",
        "swift_bic",
        "tax_id",
    },
}


def evaluate(client, rows, profile):
    predictions = []
    options = RedactionOptions(profile=profile)
    for text, _ in rows:
        result = client.redaction(text, options)
        if result.restore(result.redacted_text) != text:
            raise RuntimeError("Restoration mismatch")
        predictions.append([item.span for item in result])
    return score(rows, predictions)[0]


def main():
    release_digest()
    output = {}
    with Redact() as client:
        for name in DATA:
            heldout = load(name)[0]["heldout"]
            output[name] = {}
            for profile, fields in FIELDS.items():
                rows = [
                    (text, gold)
                    for text, gold in heldout
                    if fields.intersection(gold.values())
                ]
                report = {"documents": len(rows)}
                for setting in ("general", profile):
                    stats = evaluate(client, rows, setting)
                    report[setting] = {
                        "fields": {
                            label: bucket
                            for label, bucket in stats["by_type"].items()
                            if label in fields
                        },
                        "extra_chars": stats["extra_chars"],
                        "other_chars": stats["other_chars"],
                    }
                output[name][profile] = report
                print(name, profile, len(rows), flush=True)
    Path(__file__).with_name("profiles-v0.2.0.json").write_text(
        json.dumps(output, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
