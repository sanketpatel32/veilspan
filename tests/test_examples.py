"""Run the distributed examples using the installed base package."""

import csv
import io
import runpy
import sys
from dataclasses import replace
from pathlib import Path
from threading import Barrier

import pytest

import veilspan

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setenv("VEILSPAN_AUTO_DOWNLOAD", "0")
    monkeypatch.setenv("VEILSPAN_CLI", "no-cli-for-examples")


@pytest.mark.parametrize(
    "name, expected",
    [
        (
            "quickstart",
            (
                "Please email [EMAIL_1] about the refund.\n"
                "I sent the receipt to maya@example.org.\n"
            ),
        ),
        (
            "logs",
            (
                "POST /checkout failed from [IP_ADDRESS_1]\n"
                "Authorization: Bearer [AUTH_TOKEN_1]\n"
                "{'IP_ADDRESS': 1, 'AUTH_TOKEN': 1}\n"
            ),
        ),
        (
            "profiles",
            (
                "Patient ID: [PATIENT_ID_1]. Age: [AGE_1]. DOB: [DATE_1].\n"
                "Payment ref: [TRANSACTION_ID_1]. Amount: $48.\n"
            ),
        ),
    ],
)
def test_example(name, expected, capsys):
    runpy.run_path(str(EXAMPLES / f"{name}.py"), run_name="__main__")
    assert capsys.readouterr().out == expected


def test_csv_command(monkeypatch, capsys):
    script = str(EXAMPLES / "batch_csv.py")
    monkeypatch.setattr(sys, "argv", [script, str(EXAMPLES / "tickets.csv")])
    runpy.run_path(script, run_name="__main__")
    assert capsys.readouterr().out.splitlines() == [
        "message",
        "Please email [EMAIL_1] about the refund.",
        "Call [PHONE_1]",
        "Please email [EMAIL_1] about the refund.",
    ]


def test_csv_keeps_quoted_messages_and_discards_other_fields():
    mask_csv = runpy.run_path(str(EXAMPLES / "batch_csv.py"))["mask_csv"]
    data = io.StringIO(
        'id,message,private\n1,"Reply, please\na@example.org",other\n'
        "2,,ignored\n3,Call +1 202-555-0136,example\n"
    )
    output = io.StringIO()
    mask_csv(data, output, batch_size=2)
    output.seek(0)
    assert list(csv.reader(output)) == [
        ["message"],
        ["Reply, please\n[EMAIL_1]"],
        [""],
        ["Call [PHONE_1]"],
    ]


def test_balanced_csv_reuses_one_client_across_chunks(monkeypatch):
    opened = []
    original = veilspan.Redact

    def local_model(*, backend):
        opened.append(backend)
        return original(backend="python")

    monkeypatch.setattr(veilspan, "Redact", local_model)
    mask_csv = runpy.run_path(str(EXAMPLES / "batch_csv.py"))["mask_csv"]
    source = io.StringIO("message\na@example.org\nb@example.org\nc@example.org\n")
    output = io.StringIO()
    mask_csv(source, output, batch_size=2, balanced=True)
    assert opened == ["desertant"]
    assert output.getvalue().splitlines() == ["message", *["[EMAIL_1]"] * 3]


def test_fields_skip_only_single_whole_rules_and_preserve_order(monkeypatch):
    fields = runpy.run_path(str(EXAMPLES / "batch_csv.py"))["redact_fields"]
    email = "maya@example.org"
    mixed = f"Email {email} or call +1 202-555-0136"
    texts = [email, "Maya Chen", mixed, "192.0.2.15", mixed, email, "  "]
    with veilspan.Redact(backend="python") as client:
        expected = client.redact_many(texts)
        pending = []
        original = client.redaction

        def record(text, options=None):
            pending.append(text)
            return original(text, options)

        monkeypatch.setattr(client, "redaction", record)
        results = fields(client, iter(texts))
        assert results == expected
        assert pending == ["Maya Chen", mixed, "  "]
        results[0].items.clear()
        assert results[5].items
        assert fields(client, []) == []
        with pytest.raises(TypeError):
            fields(client, email)
        with pytest.raises(TypeError):
            fields(client, [None])


def test_fields_pass_combined_spans_and_high_recall_to_client(monkeypatch):
    text = "maya@example.org"
    whole = veilspan.redact_structured(text)
    combined = replace(whole, items=[replace(whole.items[0], source="combined")])
    monkeypatch.setattr(veilspan, "redact_structured", lambda *args: combined)
    fields = runpy.run_path(str(EXAMPLES / "batch_csv.py"))["redact_fields"]
    with veilspan.Redact(backend="python") as client:
        assert fields(client, [text]) == [whole]
        client.default_options = veilspan.RedactionOptions(high_recall=True)

        def fail(texts):
            assert list(texts) == [text]
            raise RuntimeError("model unavailable")

        monkeypatch.setattr(client, "redact_many", fail)
        with pytest.raises(RuntimeError, match="model unavailable"):
            fields(client, [text])


@pytest.mark.parametrize(
    "data", ["id,owner\n1,Lee", "message,message\n1,2", "id,message\n1", "message\n1,2"]
)
def test_csv_rejects_ambiguous_input(data):
    mask_csv = runpy.run_path(str(EXAMPLES / "batch_csv.py"))["mask_csv"]
    with pytest.raises(ValueError):
        mask_csv(io.StringIO(data), io.StringIO())


def test_parallel_batch_reuses_independent_clients_and_restores_in_order(monkeypatch):
    clients, calls = [], []
    together = Barrier(2, timeout=5)

    class Local(veilspan.Redact):
        def __init__(self):
            super().__init__(backend="python")
            clients.append(self)

        def redact_many(self, texts):
            if len(calls) < 2:
                calls.append(texts)
                together.wait()
            return super().redact_many(texts)

    monkeypatch.setattr(veilspan, "Redact", Local)
    pool = runpy.run_path(str(EXAMPLES / "parallel_batch.py"))["balanced_pool"]
    texts = ["a@example.org", "One", "a@example.org", "二", "Two", "One"]
    with pool(2) as redact_many:
        results = redact_many(iter(texts))
        assert [r.restore(r.redacted_text) for r in results] == texts
        assert results == [veilspan.redact_structured(t) for t in texts]
        assert sorted(calls) == sorted(
            [[texts[0], texts[2], texts[3]], ["One", "Two", "One"]]
        )
        results[0].items.clear()
        assert results[2].items
        assert redact_many([]) == []
        assert redact_many(["One"]) == [veilspan.redact_structured("One")]
        with pytest.raises(TypeError):
            redact_many("One")
        with pytest.raises(TypeError):
            redact_many(["One", None])
    assert len(clients) == 2
    for client in clients:
        with pytest.raises(RuntimeError, match="closed"):
            client.redaction("One")


def test_parallel_batch_propagates_failure_and_closes_clients(monkeypatch):
    closed = []

    class Failing(veilspan.Redact):
        def __init__(self):
            super().__init__(backend="python")

        def redaction(self, text, options=None):
            raise TimeoutError("example timeout")

        def close(self):
            closed.append(self)
            super().close()

    monkeypatch.setattr(veilspan, "Redact", Failing)
    pool = runpy.run_path(str(EXAMPLES / "parallel_batch.py"))["balanced_pool"]
    with pytest.raises(ValueError), pool(0):
        pass
    with pytest.raises(TimeoutError, match="example timeout"), pool(2) as redact_many:
        redact_many(["One", "Two"])
    assert len(closed) == 2
