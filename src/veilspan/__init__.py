"""Local, reversible PII masking with Python rules and optional model support."""

from typing import TYPE_CHECKING

from ._rules import redact_structured, redact_text
from ._version import __version__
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

if TYPE_CHECKING:
    from ._async import AsyncRedact, async_redact_structured, async_redact_text


def __getattr__(name: str):
    # Leave asyncio, subprocess and the thread pool out of synchronous imports.
    if name in {"AsyncRedact", "async_redact_structured", "async_redact_text"}:
        from . import _async

        return getattr(_async, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "ALL_LABELS",
    "DEFAULT_LABELS",
    "DEFAULT_MIN_SCORE",
    "AsyncRedact",
    "Label",
    "Redact",
    "RedactionItem",
    "RedactionOptions",
    "RedactionResult",
    "__version__",
    "async_redact_structured",
    "async_redact_text",
    "redact_structured",
    "redact_text",
]
