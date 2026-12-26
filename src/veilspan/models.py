"""Data models, enums, options, and results for Veilspan."""

from __future__ import annotations

import re
import sys
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

if sys.version_info >= (3, 11):
    from enum import StrEnum
else:
    from enum import Enum

    class StrEnum(str, Enum):
        """Backport of StrEnum for Python < 3.11."""

        def __str__(self) -> str:
            return str(self.value)


class Label(StrEnum):
    """Supported entity classification labels.

    Includes 21 neural model labels plus 1 deterministic label (IMEI).
    """

    # Personal Names
    GIVEN_NAME = "GIVEN_NAME"
    SURNAME = "SURNAME"

    # Addresses
    STREET_NAME = "STREET_NAME"
    BUILDING_NUMBER = "BUILDING_NUMBER"
    SECONDARY_ADDRESS = "SECONDARY_ADDRESS"
    CITY = "CITY"
    STATE = "STATE"
    ZIP_CODE = "ZIP_CODE"

    # Contact & Digital
    EMAIL = "EMAIL"
    PHONE = "PHONE"
    URL = "URL"
    IP_ADDRESS = "IP_ADDRESS"

    # Financial
    CREDIT_CARD = "CREDIT_CARD"
    BANK_ACCOUNT = "BANK_ACCOUNT"
    ROUTING_NUMBER = "ROUTING_NUMBER"
    TAX_ID = "TAX_ID"
    SSN = "SSN"

    # Identification & Documents
    GOVERNMENT_ID = "GOVERNMENT_ID"
    PASSPORT = "PASSPORT"
    DRIVERS_LICENSE = "DRIVERS_LICENSE"

    # Hardware & Telephony (Deterministic)
    IMEI = "IMEI"

    # Organizations (Detected by model, not redacted by default)
    ORG = "ORG"

    @property
    def display_name(self) -> str:
        """Human-friendly display name."""
        return self.value.replace("_", " ").title()

    @property
    def category(self) -> str:
        """Category group for styling and taxonomy."""
        if self in (Label.GIVEN_NAME, Label.SURNAME):
            return "name"
        if self in (Label.EMAIL, Label.PHONE, Label.URL, Label.IP_ADDRESS):
            return "contact"
        if self in (
            Label.CREDIT_CARD,
            Label.BANK_ACCOUNT,
            Label.ROUTING_NUMBER,
            Label.TAX_ID,
            Label.SSN,
        ):
            return "finance"
        if self in (
            Label.GOVERNMENT_ID,
            Label.PASSPORT,
            Label.DRIVERS_LICENSE,
            Label.IMEI,
        ):
            return "id"
        if self in (
            Label.STREET_NAME,
            Label.BUILDING_NUMBER,
            Label.SECONDARY_ADDRESS,
            Label.CITY,
            Label.STATE,
            Label.ZIP_CODE,
        ):
            return "address"
        if self == Label.ORG:
            return "org"
        return "other"

    @property
    def is_deterministic_only(self) -> bool:
        """Whether the label is identified exclusively through deterministic rules."""
        return self == Label.IMEI

    @classmethod
    def from_str(cls, value: str | Label) -> Label:
        """Coerce a string or Label into a valid Label enum member."""
        if isinstance(value, cls):
            return value
        cleaned = str(value).strip().upper().replace(" ", "_").replace("-", "_")
        try:
            return cls(cleaned)
        except ValueError:
            # Check if value was provided without prefix
            raise ValueError(
                f"Unknown label '{value}'. Supported labels: {[m.value for m in cls]}"
            ) from None


# All available labels
ALL_LABELS: frozenset[Label] = frozenset(Label)

# Default enabled labels: all labels except ORG (as recommended by Desert Ant Labs)
DEFAULT_LABELS: frozenset[Label] = frozenset(lbl for lbl in Label if lbl != Label.ORG)

# Recommended runtime defaults
DEFAULT_MIN_SCORE: float = 0.6


@dataclass(frozen=True, slots=True)
class RedactionItem:
    """A detected sensitive entity span with replacement placeholder.

    Attributes:
        label: The classified entity type (e.g. Label.GIVEN_NAME).
        original: The original unredacted text substring.
        placeholder: The generated substitution placeholder (e.g. '[GIVEN_NAME_1]').
        confidence: Detection probability score between 0.0 and 1.0.
        start: 0-indexed character start position in original text.
        end: 0-indexed character end position (exclusive) in original text.
    """

    label: Label
    original: str = field(repr=False)
    placeholder: str
    confidence: float
    start: int
    end: int

    @property
    def span(self) -> tuple[int, int]:
        """Character span tuple (start, end)."""
        return self.start, self.end

    def to_dict(self) -> dict[str, Any]:
        """Convert item to a JSON-serializable dictionary."""
        return {
            "label": self.label.value,
            "original": self.original,
            "placeholder": self.placeholder,
            "confidence": self.confidence,
            "start": self.start,
            "end": self.end,
        }


@dataclass(frozen=True)
class RedactionOptions:
    """Select a subset of CLI detections and set its neural confidence threshold."""

    minimum_confidence: float = DEFAULT_MIN_SCORE
    labels: frozenset[Label] = DEFAULT_LABELS
    consistent_placeholders: bool = True

    def __post_init__(self) -> None:
        if not 0 <= self.minimum_confidence <= 1:
            raise ValueError("minimum_confidence must be between 0.0 and 1.0")
        labels = frozenset(Label.from_str(label) for label in self.labels)
        if Label.ORG in labels:
            raise ValueError("The CLI does not expose organization detections")
        object.__setattr__(self, "labels", labels)


@dataclass(frozen=True, slots=True)
class RedactionResult:
    """The outcome of a text redaction operation.

    Attributes:
        original_text: The initial unredacted text.
        redacted_text: The transformed text with sensitive spans replaced by placeholders.
        items: List of all redacted items in order of appearance.
    """

    original_text: str = field(repr=False)
    redacted_text: str = field(repr=False)
    items: list[RedactionItem] = field(default_factory=list)

    def restore(self, llm_reply: str) -> str:
        """Restore known placeholders once, without expanding text inside originals."""
        mapping = {item.placeholder: item.original for item in self.items}
        return re.sub(
            r"\[[A-Z_]+_[0-9]+\]", lambda m: mapping.get(m[0], m[0]), llm_reply
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize result to a dictionary."""
        return {
            "original_text": self.original_text,
            "redacted_text": self.redacted_text,
            "items": [item.to_dict() for item in self.items],
        }

    def __len__(self) -> int:
        """Number of redacted items."""
        return len(self.items)

    def __iter__(self) -> Iterator[RedactionItem]:
        """Iterate over redacted items."""
        return iter(self.items)

    def __bool__(self) -> bool:
        """True if any items were redacted."""
        return len(self.items) > 0
