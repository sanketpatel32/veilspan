"""Read a UTF-8 ticket CSV and write only the masked message column to stdout."""

import csv
import sys
from itertools import islice
from typing import TextIO

from veilspan import Redact


def mask_csv(source: TextIO, destination: TextIO, *, batch_size: int = 100) -> None:
    if batch_size < 1:
        raise ValueError("batch_size must be positive")
    reader = csv.DictReader(source)
    if not reader.fieldnames or reader.fieldnames.count("message") != 1:
        raise ValueError("Expected one column named message")
    writer = csv.writer(destination, lineterminator="\n")
    writer.writerow(["message"])
    with Redact(backend="python") as client:
        while rows := list(islice(reader, batch_size)):
            if any(row["message"] is None or None in row for row in rows):
                raise ValueError("Check the column count and CSV quoting")
            for result in client.redact_many(row["message"] for row in rows):
                writer.writerow([result.redacted_text])


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python examples/batch_csv.py examples/tickets.csv")
    with open(sys.argv[1], encoding="utf-8-sig", newline="") as tickets:
        mask_csv(tickets, sys.stdout)
