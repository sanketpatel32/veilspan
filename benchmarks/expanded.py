"""Fresh English evaluation records. Keep raw documents and predictions local."""

import ast
import hashlib
import json
from collections import Counter

import pyarrow.parquet as pq
from corpus import DATA, dataset_path, load

# The same frozen holdout in results-v0.2.0.json stays available separately.
FRESH = {"gretel": 2000, "nemotron": 5000}
SOURCES = {
    "finance": (
        "gretelai/synthetic_pii_finance_multilingual",
        "7b844d16738527a04264f50214cb426a4cea0897",
        "c02b06d3c5b7c375525136d6f74acc52ab8fc07fa863d0aa50734910ec0ef2ad",
        "data/English_test-00000-of-00001.parquet",
    ),
    "ylemis": (
        "Pranshurs/ylemis-india-pii-benchmark",
        "dafb239bab71cd336549de70d3328afc5a1cb652",
        "7003719c62f451b68ec68280fbccaca12990718ad9ee7aacbcaba66c4c43f914",
        "benchmark.jsonl",
    ),
    "mozilla": (
        "Mozilla/smart-pii-redactor-data",
        "13c869fa4e7cdfdb97fb89953d58952240472096",
        "822d034f891695a76fec02666c6b0bce93a93e36c59550838e27a2c29da4e343",
        "data/test.parquet",
    ),
    "tamarillo": (
        "Tamarillo/agent-pii-secrets-2026",
        "6aff3d2484475f14b6cbb633308b083153d1a5e4",
        "5b60802dbe64eb0f2a4cee69aa417f5d3b9d26a2b734cedb826a7328550a931a",
        "data/phi4_ood_test.jsonl",
    ),
}
REPLACE = {
    "PERSON",
    "STREET_ADDRESS",
    "DOB",
    "ID_IN_CONTEXT",
    "SECRET_IN_CONTEXT",
    "USERNAME",
}
ALIASES = {
    "person": "name",
    "phone": "phone_number",
    "indian_phone": "phone_number",
    "email_address": "email",
    "medical_id": "medical_record_number",
    "credit_card": "credit_card_number",
    "card": "credit_card_number",
    "dob": "date_of_birth",
    "bank_account": "account_number",
    "swift_bic_code": "swift_bic",
}


def parse(name, row):
    if name == "finance":
        text = row["generated_text"]
        spans = ast.literal_eval(row["pii_spans"])
    else:
        text = row["text"]
        spans = row["entities" if name == "ylemis" else "spans"]
    gold = {}
    for span in spans:
        start, end = span["start"], span["end"]
        if not 0 <= start < end <= len(text):
            raise ValueError("invalid_offset")
        if name == "mozilla" and span["label"] not in REPLACE:
            continue
        if (start, end) in gold:
            raise ValueError("duplicate_span")
        label = span["type" if name in {"mozilla", "ylemis"} else "label"].lower()
        gold[start, end] = ALIASES.get(label, label)
    return text, gold


def supplement(name, seen):
    repo, revision, checksum, filename = SOURCES[name]
    path = dataset_path(name, (repo, revision, checksum), filename)
    if path.suffix == ".parquet":
        records = pq.read_table(path).to_pylist()
    else:
        records = [
            json.loads(line) for line in path.read_text(encoding="utf8").splitlines()
        ]
    selected, examples = [], []
    skipped = Counter()
    for index, row in enumerate(records):
        if row["language"] not in {"English", "en", "en-IN"}:
            skipped["other_language"] += 1
            continue
        if name == "mozilla":
            # Exclude material from other corpora and rows containing unscored
            # spans. Only the publisher's six replace labels are sensitive.
            if row["license"] != "project-generated":
                skipped["other_source"] += 1
                continue
            if any(s["label"] == "IGNORE" for s in row["spans"]):
                skipped["unscored_span"] += 1
                continue
        text, gold = parse(name, row)
        if text in seen:
            skipped["duplicate_text"] += 1
            continue
        seen.add(text)
        selected.append(index)
        examples.append((text, gold))
    return examples, {
        "file": filename,
        "skipped": dict(skipped),
        "row_index_sha256": hashlib.sha256(
            ",".join(map(str, selected)).encode()
        ).hexdigest(),
    }


def panels(smoke=False):
    seen = set()
    for name, source in {**DATA, **SOURCES}.items():
        if name in FRESH:
            groups, selection = load(name, fresh=FRESH[name], exclude=seen)
            rows = groups["expanded"]
        else:
            rows, selection = supplement(name, seen)
        repo, revision, checksum = source[:3]
        yield (
            name,
            dict(repo=repo, revision=revision, sha256=checksum, **selection),
            {"expanded": rows[:30] if smoke else rows},
        )
