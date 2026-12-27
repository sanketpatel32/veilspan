"""Compile larger, infrequently used rules on their first relevant input."""

import re
from functools import cache


@cache
def compile_rule(pattern: str) -> re.Pattern[str]:
    """Only pass built-in expressions here. Never cache input or custom terms."""
    return re.compile(pattern, re.IGNORECASE)
