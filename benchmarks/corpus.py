"""Pinned English test sets. Never use a detector's output to select rows."""

import ast
import hashlib
import urllib.request
from collections import Counter
from pathlib import Path

import pyarrow.parquet as pq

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
# Fixed before evaluation. The all-category headline still includes every label.
DIRECT = {
    "name",
    "first_name",
    "last_name",
    "email",
    "phone_number",
    "street_address",
    "address",
    "ssn",
    "national_id",
    "date_of_birth",
    "medical_record_number",
    "employee_id",
    "customer_id",
    "account_number",
    "credit_card_number",
    "credit_debit_card",
    "bank_routing_number",
    "tax_id",
}


def dataset_path(name, source=None, filename="data/test-00000-of-00001.parquet"):
    repo, revision, checksum = source or DATA[name]
    path = Path(".cache") / (name + Path(filename).suffix)
    path.parent.mkdir(exist_ok=True)
    if not path.exists():
        url = f"https://huggingface.co/datasets/{repo}/resolve/{revision}/{filename}"
        urllib.request.urlretrieve(url, path)
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != checksum:
            raise ValueError(f"Dataset checksum mismatch for {path}")
    return path


def annotations(row, name):
    text = row["text"]
    key = "entities" if name == "gretel" else "spans"
    gold = {}
    for item in ast.literal_eval(row[key]):
        if name == "gretel":
            value = str(item["entity"])
            if text.count(value) != 1:
                raise ValueError("ambiguous_literal")
            a = text.index(value)
            b = a + len(value)
            label = item["types"][0]
        else:
            a, b, label = item["start"], item["end"], item["label"]
            if (
                not 0 <= a < b <= len(text)
                or text[a:b].casefold() != str(item["text"]).casefold()
            ):
                raise ValueError("invalid_offset")
        if (a, b) in gold:
            raise ValueError("duplicate_span")
        gold[a, b] = label
    return text, gold


def load(name, smoke=False, *, fresh=None, exclude=None):
    """Reserve a new set after the original, pilot and initial validation records."""
    key = "entities" if name == "gretel" else "spans"
    path = dataset_path(name)
    prior = next(
        pq.ParquetFile(path).iter_batches(1000, columns=["uid", "text", key])
    ).to_pylist()
    if smoke and fresh is None:
        return {"original": [annotations(r, name) for r in prior[:30]]}, {}
    original = [annotations(r, name) for r in prior[:500]]
    seen = {r["uid"] for r in prior}
    texts = {r["text"] for r in prior}
    uids = pq.read_table(path, columns=["uid"])["uid"].to_pylist()
    # For repeated identifiers the first row in file order is the candidate.
    indices = {}
    for i, uid in enumerate(uids):
        if uid not in seen:
            indices.setdefault(uid, i)
    order = sorted(
        indices, key=lambda x: hashlib.sha256(("veilspan-0.2:" + x).encode()).digest()
    )
    # The first candidate was checked against the first 1,000 IDs in hash
    # order. Its aggregate scores informed field parsing, so exclude that set
    # and any copies of its texts from the final holdout as well.
    table = pq.read_table(path, columns=["text", key])
    used = [indices[u] for u in order[:1000]]
    texts.update(table["text"].take(used).to_pylist())
    if fresh is not None:
        # The published holdout used the next 1,000 IDs without skips. Also
        # exclude all its texts, in case a different ID points to the same text.
        prior_indices = [indices[u] for u in order[1000:2000]]
        texts.update(table["text"].take(prior_indices).to_pylist())
        if exclude is not None:
            exclude.update(texts)
            texts = exclude
        order = order[2000 : 2000 + fresh]
    else:
        order = order[1000:2500]
    rows = table.take([indices[u] for u in order])
    skipped = Counter()
    selected = []
    held = []
    for uid, row in zip(order, rows.to_pylist(), strict=True):
        if row["text"] in texts:
            skipped["duplicate_text"] += 1
            continue
        try:
            example = annotations(row, name)
        except ValueError as error:
            if str(error) not in {
                "ambiguous_literal",
                "invalid_offset",
                "duplicate_span",
            }:
                raise
            skipped[str(error)] += 1
            continue
        selected.append(indices[uid])
        held.append(example)
        texts.add(row["text"])
        if fresh is None and len(held) == 1000:
            break
    if fresh is None and len(held) != 1000:
        raise RuntimeError("Insufficient scorable documents")
    digest = hashlib.sha256(",".join(map(str, selected)).encode()).hexdigest()
    groups = (
        {"original": original, "heldout": held} if fresh is None else {"expanded": held}
    )
    return groups, {
        "skipped": dict(skipped),
        "row_index_sha256": digest,
    }


def clean_texts():
    """A separate synthetic false-alarm check with no private information."""
    return [
        pattern.format(n=n)
        for n in (17, 102, 1024, 76543, 7654321)
        for pattern in (
            "Updated {n} rows without errors.",
            "The queue contains {n} events.",
            "Select the first {n} records and refresh.",
            "Size limit exceeded by {n} bytes.",
            "Add {n} milliseconds to the request timeout.",
            "Build {n} passed the regression tests.",
            "Processing {n} transactions in dry run mode.",
            "Cache hit rate is 98% across {n} lookups.",
            "GET /v2/items?limit={n} returned HTTP 200.",
            "New issue #{n} opened in the public repository.",
            "This test has {n} assertions.",
            "Report page {n} is blank.",
            "Set the variable to {n} and restart.",
            "Version 3.14.1 has {n} downloads.",
            "Move {n} units from stock to the sales floor.",
            "Log level INFO. Replayed {n} messages.",
            "No address was provided for order #{n}.",
            "There are {n} active filters on the overview.",
            "List {n} customer ID fields with missing values.",
            "The credit card column has {n} empty cells.",
        )
    ]
