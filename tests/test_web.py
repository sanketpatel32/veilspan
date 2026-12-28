"""Exercise the example request contract without installing a framework."""

import json
import runpy
from pathlib import Path

import pytest

web = runpy.run_path(
    str(Path(__file__).resolve().parents[1] / "examples/web/common.py")
)


@pytest.mark.parametrize(
    "media,length,status",
    [
        ("application/json; charset=utf-8", "16384", 0),
        ("text/plain", "1", 415),
        ("application/json", "", 411),
        ("application/json", "16385", 413),
        ("application/json", "-1", 400),
        ("application/json", "0" * 10000, 400),
    ],
)
def test_headers(media, length, status):
    assert web["check_headers"](media, length) == status


@pytest.mark.parametrize(
    "body",
    [
        b'{"text":"private","text":"next"}',
        b'{"text":"private","debug":true}',
        b'{"text":"private\\ud800"}',
        b'{"text":null}',
        b'{"text":{"text":"private"}}',
        b"[]",
        b"",
        b"\xff",
    ],
)
def test_bad_request_is_generic(body):
    assert web["mask"](body) == ({"error": "invalid_request"}, 400)


def test_mask_response_limits_and_no_mapping():
    assert web["mask"](b'{"text":"Contact jo@example.org"}') == (
        {"redacted_text": "Contact [EMAIL_1]"},
        200,
    )
    for count, status in [(8192, 200), (8193, 413)]:
        body = json.dumps({"text": "a" * count}).encode()
        assert web["mask"](body)[1] == status
    assert web["mask"](b"x" * 16_385)[1] == 413
    assert web["HEADERS"] == {"Cache-Control": "no-store"}
