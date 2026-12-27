"""Read a UTF-8 ticket CSV and write only the masked message column to stdout."""

import argparse
import csv
import sys
from collections.abc import Iterable
from itertools import islice
from typing import TextIO

from veilspan import Redact, RedactionResult, redact_structured


def redact_fields(client: Redact, texts: Iterable[str]) -> list[RedactionResult]:
    """Use an open Balanced client for a bounded batch of standalone fields."""
    if isinstance(texts, (str, bytes)):
        raise TypeError("Pass an iterable of fields, not a single string")
    options = client.default_options
    if options.high_recall:
        return client.redact_many(texts)

    results = []
    pending = []
    for text in texts:
        result = redact_structured(text, options)
        # In 0.2.0 a single rule spanning the whole field wins every overlap.
        # A union of smaller masks can still change when the model adds a span.
        if not (
            len(result.items) == 1
            and result.items[0].source == "rule"
            and result.items[0].span == (0, len(text))
        ):
            pending.append(len(results))
        results.append(result)
    modeled = client.redact_many(results[i].original_text for i in pending)
    for i, result in zip(pending, modeled, strict=True):
        results[i] = result
    return results


def mask_csv(
    source: TextIO,
    destination: TextIO,
    *,
    batch_size: int = 100,
    balanced: bool = False,
) -> None:
    if batch_size < 1:
        raise ValueError("batch_size must be positive")
    reader = csv.DictReader(source)
    if not reader.fieldnames or reader.fieldnames.count("message") != 1:
        raise ValueError("Expected one column named message")
    writer = csv.writer(destination, lineterminator="\n")
    writer.writerow(["message"])
    # Keep one model open for the entire file. Repeats are reused within a chunk.
    with Redact(backend="desertant" if balanced else "python") as client:
        while rows := list(islice(reader, batch_size)):
            if any(row["message"] is None or None in row for row in rows):
                raise ValueError("Check the column count and CSV quoting")
            texts = (row["message"] for row in rows)
            results = (
                redact_fields(client, texts) if balanced else client.redact_many(texts)
            )
            for result in results:
                writer.writerow([result.redacted_text])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", help="Ticket CSV with a message column")
    parser.add_argument(
        "--balanced", action="store_true", help="Use the local model as well as rules"
    )
    args = parser.parse_args()
    with open(args.file, encoding="utf-8-sig", newline="") as tickets:
        mask_csv(tickets, sys.stdout, balanced=args.balanced)
