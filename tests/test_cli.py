"""Exercise the real UTF-8 stdin and stdout pipes without a model."""

import json
import os
import subprocess
import sys

import pytest

from veilspan import redact_structured


def redact(data, *args):
    return subprocess.run(
        [sys.executable, "-m", "veilspan", "redact", *args],
        check=False,
        input=data,
        capture_output=True,
        env={**os.environ, "VEILSPAN_CLI": "unused", "VEILSPAN_AUTO_DOWNLOAD": "0"},
        timeout=15,
    )


def test_document_preserves_newlines_and_masks_multiline_values():
    text = (
        "🔒 [EMAIL_1] alice@example.org\r\n"
        "-----BEGIN PRIVATE KEY-----\nexample only\n-----END PRIVATE KEY-----\r\n"
        "other@example.org"
    )
    result = redact(text.encode(), "--summary")
    expected = redact_structured(text)
    assert result.returncode == 0
    assert (
        result.stdout.decode()
        == "🔒 [EMAIL_1] [EMAIL_2]\r\n[PRIVATE_KEY_1]\r\n[EMAIL_3]"
    )
    assert json.loads(result.stderr) == expected.summary()


def test_lines_reset_numbering_and_summarize_across_batches():
    line = "CVV: 123, Age: 34, foo@example.org"
    data = (line + "\r\n\n") * 51 + "bar@example.org"
    result = redact(
        data.encode(),
        "--lines",
        "--profile",
        "finance",
        "--label",
        "payment-code",
        "--label",
        "EMAIL",
        "--summary",
    )
    assert result.returncode == 0
    assert result.stdout.decode() == (
        "CVV: [PAYMENT_CODE_1], Age: 34, [EMAIL_1]\r\n\n" * 51 + "[EMAIL_1]"
    )
    assert json.loads(result.stderr) == {
        "detections": 103,
        "characters_masked": 51 * 3 + 52 * len("foo@example.org"),
        "by_label": {"PAYMENT_CODE": 51, "EMAIL": 52},
        "by_source": {"rule": 103},
    }


@pytest.mark.parametrize("args", [(), ("--lines",)])
def test_empty_stdin_is_quiet(args):
    result = redact(b"", *args)
    assert result.returncode == 0
    assert result.stdout == result.stderr == b""


@pytest.mark.parametrize("args", [("--label", "unknown"), ("--label", "ORG"), ()])
def test_bad_options_and_invalid_utf8_do_not_echo_input(args):
    result = redact(b"private@example.org\xff", *args)
    assert result.returncode != 0
    assert not result.stdout
    assert b"private" not in result.stderr
    assert b"Traceback" not in result.stderr


def test_lines_stops_at_private_key_before_writing_its_contents():
    result = redact(
        b"-----BEGIN RSA PRIVATE KEY-----\r\nexample body\r\n-----END RSA PRIVATE KEY-----",
        "--lines",
    )
    assert result.returncode != 0
    assert result.stdout == b""
    assert b"without --lines" in result.stderr
    assert b"example body" not in result.stderr


def test_private_terms_from_utf8_file(tmp_path):
    path = tmp_path / "terms.txt"
    path.write_bytes("Élodie\r\nProject X".encode("utf-8-sig"))
    result = redact(
        "Élodie: Project X, a@example.org".encode(), "--terms-file", str(path)
    )
    assert result.returncode == 0
    assert result.stdout == b"[CUSTOM_1]: [CUSTOM_2], [EMAIL_1]"
    assert not result.stderr


@pytest.mark.parametrize("content", [b"", b"private\n \n", b"private\xff"])
def test_unusable_terms_file_fails_before_output(tmp_path, content):
    path = tmp_path / "terms.txt"
    path.write_bytes(content)
    result = redact(b"private", "--terms-file", str(path))
    assert result.returncode != 0
    assert not result.stdout
    assert b"private" not in result.stderr


def test_custom_label_and_file_must_agree(tmp_path):
    path = tmp_path / "terms.txt"
    path.write_text("Project X", encoding="utf-8")
    for flags in (
        ("--label", "CUSTOM"),
        ("--label", "EMAIL", "--terms-file", str(path)),
    ):
        result = redact(b"Project X", *flags)
        assert result.returncode != 0
        assert not result.stdout
        assert b"Project X" not in result.stderr


def test_jsonl_only_emits_selected_field_and_preserves_record_boundaries():
    records = [
        {"message": "Hello Ana Lee,\nEmail ana@example.org", "private": "hidden"},
        {"message": "🚲 lee@example.org", "owner": {"email": "hidden"}},
    ]
    data = "\n".join(json.dumps(row) for row in records)
    result = redact(
        data.encode(), "--jsonl", "message", "--summary", "--batch-size", "1"
    )
    assert result.returncode == 0
    assert [json.loads(line) for line in result.stdout.splitlines()] == [
        {"message": "Hello [PERSON_1],\nEmail [EMAIL_1]"},
        {"message": "🚲 [EMAIL_1]"},
    ]
    assert json.loads(result.stderr)["by_label"] == {"PERSON": 1, "EMAIL": 2}


@pytest.mark.parametrize(
    "record",
    [
        b"private",
        b'{"private":true}',
        b'{"m":null}',
        b'{"m":"private","m":"ok"}',
        b"[]",
        b'{"m":"private","n":NaN}',
    ],
)
def test_jsonl_rejects_malformed_or_ambiguous_records(record):
    result = redact(
        b'{"m":"one@example.org"}\n' + record, "--jsonl", "m", "--batch-size", "1"
    )
    assert result.returncode != 0
    assert json.loads(result.stdout) == {"m": "[EMAIL_1]"}
    assert b"line 2" in result.stderr
    assert b"private" not in result.stderr
    assert b"Traceback" not in result.stderr


@pytest.mark.parametrize("mode", [(), ("--lines",), ("--jsonl", "m")])
def test_cli_limits_reject_oversized_records_without_truncating(mode):
    result = redact(b"private@example.org", *mode, "--max-chars", "5")
    assert result.returncode != 0
    assert not result.stdout
    assert b"max-chars" in result.stderr
    assert b"private" not in result.stderr


def test_cli_limits_count_characters():
    data = "🚲é\n".encode()
    result = redact(data, "--lines", "--max-chars", "3")
    assert result.returncode == 0
    assert result.stdout == data


def test_jsonl_rejects_a_split_key():
    result = redact(b'{"message":"-----BEGIN PRIVATE KEY-----"}', "--jsonl", "message")
    assert result.returncode != 0
    assert not result.stdout


def test_basic_client_skips_model_and_dictionary_imports():
    code = """
import sys
before = set(sys.modules)
from veilspan import Redact
with Redact(backend='python') as client:
    assert client.redaction('test@example.org').redacted_text == '[EMAIL_1]'
unused = {'asyncio', 'veilspan._async', 'subprocess', 'shutil', 'concurrent.futures.thread', 'veilspan._presidio',
          'ahocorasick_rs', 'presidio_analyzer', 'spacy'}
assert not (unused & (set(sys.modules) - before))
"""
    subprocess.run([sys.executable, "-c", code], check=True, timeout=15)


def test_cli_text_only_stream_matches_summary_output():
    payload = (
        b"Cookie: sid=secret-demo; theme=dark\n"
        b"Account number: 1234-5678-9012\n"
        b"Cookie: sid=secret-demo; theme=dark\n"
        b"Email another@example.org"
    )
    plain = redact(payload, "--lines", "--batch-size", "3")
    counted = redact(payload, "--lines", "--batch-size", "3", "--summary")
    assert plain.returncode == counted.returncode == 0
    assert plain.stdout == counted.stdout
    assert not plain.stderr
    assert b"secret-demo" not in plain.stdout
    assert json.loads(counted.stderr)["by_label"] == {
        "AUTH_TOKEN": 2,
        "BANK_ACCOUNT": 1,
        "EMAIL": 1,
    }
