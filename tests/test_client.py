"""Offline contract tests plus opt-in tests against the published CLI."""

import os
from concurrent.futures import Future, ThreadPoolExecutor, TimeoutError
from threading import Event, Lock
from unittest.mock import Mock

import pytest

from veilspan import Label, Redact, RedactionOptions
from veilspan.client import _decode


def email(value, n=1):
    return {
        "original": value,
        "label": "EMAIL",
        "confidence": 1,
        "placeholder": f"[EMAIL_{n}]",
    }


def test_literal_token_unicode_and_repeated_value():
    value = "test@example.org"
    text = f"🔒 [EMAIL_1] {value}\n{value}"
    data = {
        "items": [email(value), email(value, 2)],
        "redacted": "🔒 [EMAIL_1] [EMAIL_1]\n[EMAIL_2]",
    }
    result = _decode(text, data, RedactionOptions())
    assert result.redacted_text == "🔒 [EMAIL_1] [EMAIL_2]\n[EMAIL_2]"
    assert result.restore(result.redacted_text) == text
    assert all(text[i.start : i.end] == value for i in result)
    assert value not in repr(result)
    unique = _decode(text, data, RedactionOptions(consistent_placeholders=False))
    assert unique.redacted_text.endswith("[EMAIL_2]\n[EMAIL_3]")


def test_only_second_occurrence_is_masked():
    data = {"items": [email("a@b.co")], "redacted": "a@b.co [EMAIL_1]"}
    text = "a@b.co a@b.co"
    assert _decode(text, data, RedactionOptions()).items[0].start == 7
    assert not _decode(text, data, RedactionOptions(labels=frozenset({Label.PHONE})))


def test_cannot_silently_lose_input():
    for items in ([], [email("a@b.co")], [email("")]):
        with pytest.raises(ValueError):
            _decode(
                "Hello", {"items": items, "redacted": "[EMAIL_1]"}, RedactionOptions()
            )


def test_missing_cli(monkeypatch, tmp_path):
    monkeypatch.delenv("VEILSPAN_CLI", raising=False)
    monkeypatch.setenv("PATH", "")
    monkeypatch.setenv("VEILSPAN_CACHE_DIR", str(tmp_path))
    monkeypatch.setenv("VEILSPAN_AUTO_DOWNLOAD", "0")
    with pytest.raises(FileNotFoundError, match="VEILSPAN_CLI"):
        Redact()


@pytest.fixture
def offline_client():
    client = Redact.__new__(Redact)
    client._process = Mock()
    client._process.poll.return_value = None
    client._id = 0
    client._lock = Lock()
    client.timeout = 5
    with ThreadPoolExecutor(max_workers=1) as worker:
        client._worker = worker
        yield client


def test_request_is_written_before_local_work(offline_client):
    client = offline_client
    sent, local = Event(), Event()

    def send(message):
        assert message == {"method": "test", "params": {}, "id": 1}
        sent.set()

    def receive():
        assert local.wait(3)
        return {"ok": True}

    def detect():
        assert sent.is_set()
        local.set()

    client._send = send
    client._receive = receive
    assert client._request("test", {}, detect) == {"ok": True}


def test_failed_write_does_not_start_detection(offline_client):
    client = offline_client
    client._send = Mock(side_effect=BrokenPipeError)
    client._receive = Mock()
    during = Mock()
    with pytest.raises(BrokenPipeError):
        client._request("test", {}, during)
    client._receive.assert_not_called()
    during.assert_not_called()


def test_local_timeout_drains_reply_and_keeps_cli_usable(offline_client):
    client = offline_client
    client._send = Mock()
    client._receive = Mock(side_effect=[{"id": 1}, {"id": 2}])
    with pytest.raises(TimeoutError, match="local"):
        client._request("first", {}, Mock(side_effect=TimeoutError("local")))
    client._process.kill.assert_not_called()
    assert client._request("second", {}) == {"id": 2}


@pytest.mark.parametrize("operation", ["send", "receive"])
def test_shared_deadline_stops_stalled_pipe(offline_client, operation, monkeypatch):
    client = offline_client
    client._worker = Mock()
    sent = Future()
    if operation == "receive":
        sent.set_result(None)
    client._worker.submit.side_effect = [sent, Future()]
    # Advance the clock without sleeping or blocking a real pipe.
    monkeypatch.setattr("veilspan.client.monotonic", Mock(side_effect=[10, 15, 15]))
    with pytest.raises(TimeoutError, match="timed out"):
        client._request("test", {})
    client._process.kill.assert_called_once_with()
    client._process.wait.assert_called_once_with()


def test_busy_client_times_out_without_killing_active_request(offline_client):
    offline_client.timeout = 0.01
    with offline_client._lock, pytest.raises(TimeoutError, match="waiting"):
        offline_client._request("test", {})
    offline_client._process.kill.assert_not_called()
    assert offline_client._id == 0


@pytest.mark.parametrize("timeout", [float("nan"), float("inf"), 0, -1])
def test_invalid_deadlines_are_rejected(timeout):
    with pytest.raises(ValueError, match="timeout"):
        Redact(backend="python", timeout=timeout)


@pytest.mark.parametrize("line", [b"private", b"[]", b'{"id":0,"result":"private"}'])
def test_malformed_responses_do_not_expose_data(offline_client, line):
    offline_client._process.stdout = [line]
    with pytest.raises(RuntimeError, match="CLI failed") as error:
        offline_client._receive()
    assert "private" not in str(error.value)


def test_invalid_model_detection_fails_without_echoing_labels_or_values(offline_client):
    offline_client._backend = "desertant"
    item = email("user@example.org")
    item["label"] = "private"
    data = {"items": [item], "redacted": "[EMAIL_1]"}
    offline_client._request = Mock(return_value={"structuredContent": data})
    with pytest.raises(RuntimeError, match="Invalid redaction CLI response") as error:
        offline_client.redaction(item["original"], RedactionOptions())
    assert "private" not in str(error.value)
    assert "user@example.org" not in str(error.value)


@pytest.mark.skipif(
    not os.environ.get("VEILSPAN_LIVE"), reason="requires official CLI and model"
)
def test_live():
    with Redact.from_pretrained() as client:
        for text in [
            "",
            "\t\n",
            "🚲 Élodie: [EMAIL_1] alice@example.com.\n",
            "a@example.org " * 200,
        ]:
            result = client.redaction(text)
            assert result.restore(result.redacted_text) == text
            assert "@" not in result.redacted_text
            assert all(text[i.start : i.end] == i.original for i in result)
        with ThreadPoolExecutor(max_workers=3) as pool:
            inputs = [f"Contact user{i}@example.com." for i in range(10)]
            for result, raw in zip(
                pool.map(client.redaction, inputs), inputs, strict=True
            ):
                assert result.restore(result.redacted_text) == raw
                assert result.items[-1].label == Label.EMAIL
    with pytest.raises(RuntimeError, match="closed"):
        client.redaction("Example")
