"""Run the distributed examples using the installed base package."""

import csv
import io
import runpy
import sys
from pathlib import Path

import pytest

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


@pytest.mark.parametrize(
    "data", ["id,owner\n1,Lee", "message,message\n1,2", "id,message\n1", "message\n1,2"]
)
def test_csv_rejects_ambiguous_input(data):
    mask_csv = runpy.run_path(str(EXAMPLES / "batch_csv.py"))["mask_csv"]
    with pytest.raises(ValueError):
        mask_csv(io.StringIO(data), io.StringIO())
