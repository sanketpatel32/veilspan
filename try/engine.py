"""Worker entry points. Only a restored reply may return an original value on purpose."""

import json
import sys
from time import perf_counter

sys.path.insert(0, "/veilspan.whl")
from veilspan import RedactionOptions, redact_structured

_result = None


def redact(text, profile):
    """Pass user text as data and label only tokens generated in this call."""
    global _result
    forget()
    if not 0 < len(text) <= 2000:
        raise ValueError("Invalid message length")
    options = RedactionOptions(profile=profile)
    start = perf_counter()
    result = redact_structured(text, options)
    elapsed = perf_counter() - start
    parts = []
    cursor = 0
    for item in result:
        parts.append([text[cursor : item.start], item.placeholder])
        cursor = item.end
    _result = result
    return json.dumps(
        {
            "parts": parts,
            "tail": text[cursor:],
            "counts": result.summary()["by_label"],
            "ms": elapsed * 1000,
        }
    )


def restore(draft):
    if _result is None or not 0 < len(draft) <= 2000:
        raise ValueError("No current message or invalid draft")
    return _result.restore(draft)


def forget():
    global _result
    _result = None
