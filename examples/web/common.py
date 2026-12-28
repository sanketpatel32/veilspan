"""Shared JSON contract. Never serialize the input, exceptions or a restore map."""

import json

from veilspan import RedactionOptions, redact_text

LIMIT = 16_384
MAX_CHARS = 8192
OPTIONS = RedactionOptions(max_chars=MAX_CHARS)
HEADERS = {"Cache-Control": "no-store"}


def check_headers(content_type: str, length: str) -> int:
    if content_type.partition(";")[0].strip().lower() != "application/json":
        return 415
    if not length:
        return 411
    if not length.isascii() or not length.isdecimal() or len(length) > 20:
        return 400
    return 413 if int(length) > LIMIT else 0


def _single_field(pairs):
    if len(pairs) != 1 or pairs[0][0] != "text":
        raise ValueError("Expected one text field")
    return dict(pairs)


def mask(body: bytes) -> tuple[dict[str, str], int]:
    if len(body) > LIMIT:
        return {"error": "payload_too_large"}, 413
    try:
        record = json.loads(body.decode("utf-8"), object_pairs_hook=_single_field)
        text = record["text"]
        if not isinstance(text, str):
            raise TypeError("Expected a string")
        text.encode("utf-8")  # Reject escaped, unpaired surrogates.
    except (TypeError, ValueError, RecursionError):
        return {"error": "invalid_request"}, 400
    if len(text) > MAX_CHARS:
        return {"error": "payload_too_large"}, 413
    return {"redacted_text": redact_text(text, OPTIONS)}, 200
