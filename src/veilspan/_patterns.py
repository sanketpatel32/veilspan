"""Compile larger, infrequently used rules on their first relevant input."""

import re
from functools import cache

try:
    from re2 import compile as _compile
except ImportError:
    _compile = None


@cache
def _ascii_rule(pattern: str):
    assert _compile is not None
    return _compile("(?i)" + pattern)


def field_matches(pattern: re.Pattern[str], text: str, lower: str | None = None):
    """Use only with RE2-compatible, case-insensitive field expressions.

    Byte matches cost less than converting UTF-8 offsets back to characters.
    On ASCII the offsets coincide. Callers read values from the original text.
    Only supply lower for patterns whose literals are already lowercase.
    """
    if text.isascii():
        if _compile is not None and len(text) >= 192:
            return _ascii_rule(pattern.pattern).finditer(text.encode("ascii"))
        if lower is not None:
            return _lower_rule(pattern.pattern).finditer(lower)
    return pattern.finditer(text)


@cache
def _lower_rule(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern)


@cache
def compile_rule(pattern: str) -> re.Pattern[str]:
    """Only pass built-in expressions here. Never cache input or custom terms."""
    return re.compile(pattern, re.IGNORECASE)
