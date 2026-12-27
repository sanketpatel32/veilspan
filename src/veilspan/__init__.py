"""Local, reversible PII masking with Python rules and optional model support."""

from ._rules import redact_structured
from .client import Redact
from .models import (
    ALL_LABELS,
    DEFAULT_LABELS,
    DEFAULT_MIN_SCORE,
    Label,
    RedactionItem,
    RedactionOptions,
    RedactionResult,
)

__all__ = [
    "ALL_LABELS",
    "DEFAULT_LABELS",
    "DEFAULT_MIN_SCORE",
    "Label",
    "Redact",
    "RedactionItem",
    "RedactionOptions",
    "RedactionResult",
    "redact_structured",
]
