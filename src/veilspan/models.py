"""Data models, enums, options, and results for Veilspan."""

from __future__ import annotations

import re
import sys
from collections.abc import Iterator
from dataclasses import dataclass, field
from functools import cached_property
from typing import Any, Literal

_TOKEN = re.compile(r"\[[A-Z_]+_[0-9]+\]")

if sys.version_info >= (3, 11):
    from enum import StrEnum
else:
    from enum import Enum

    class StrEnum(str, Enum):
        """Backport of StrEnum for Python < 3.11."""

        def __str__(self) -> str:
            return str(self.value)


class Label(StrEnum):
    """Categories emitted by the official CLI, local rules and optional Presidio."""

    # Personal Names
    GIVEN_NAME = "GIVEN_NAME"
    SURNAME = "SURNAME"
    PERSON = "PERSON"

    # Addresses
    STREET_NAME = "STREET_NAME"
    BUILDING_NUMBER = "BUILDING_NUMBER"
    SECONDARY_ADDRESS = "SECONDARY_ADDRESS"
    CITY = "CITY"
    STATE = "STATE"
    ZIP_CODE = "ZIP_CODE"
    STREET_ADDRESS = "STREET_ADDRESS"
    LOCATION = "LOCATION"

    # Contact & Digital
    EMAIL = "EMAIL"
    USERNAME = "USERNAME"
    PHONE = "PHONE"
    URL = "URL"
    IP_ADDRESS = "IP_ADDRESS"

    # Credentials in logs and configuration
    API_KEY = "API_KEY"
    AUTH_TOKEN = "AUTH_TOKEN"
    PASSWORD = "PASSWORD"
    PRIVATE_KEY = "PRIVATE_KEY"
    DATABASE_URI = "DATABASE_URI"

    # Financial
    CREDIT_CARD = "CREDIT_CARD"
    BANK_ACCOUNT = "BANK_ACCOUNT"
    ROUTING_NUMBER = "ROUTING_NUMBER"
    TAX_ID = "TAX_ID"
    SSN = "SSN"
    PAYMENT_CODE = "PAYMENT_CODE"
    TRANSACTION_ID = "TRANSACTION_ID"
    SWIFT_CODE = "SWIFT_CODE"

    # Identification & Documents
    GOVERNMENT_ID = "GOVERNMENT_ID"
    PASSPORT = "PASSPORT"
    DRIVERS_LICENSE = "DRIVERS_LICENSE"
    EMPLOYEE_ID = "EMPLOYEE_ID"
    CUSTOMER_ID = "CUSTOMER_ID"
    MEDICAL_RECORD_NUMBER = "MEDICAL_RECORD_NUMBER"
    PATIENT_ID = "PATIENT_ID"
    HEALTH_PLAN_ID = "HEALTH_PLAN_ID"
    PROVIDER_ID = "PROVIDER_ID"
    IDENTIFIER = "IDENTIFIER"
    DATE = "DATE"
    TIME = "TIME"
    AGE = "AGE"
    OTHER = "OTHER"
    CUSTOM = "CUSTOM"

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
        if self in (Label.GIVEN_NAME, Label.SURNAME, Label.PERSON):
            return "name"
        if self in (
            Label.EMAIL,
            Label.USERNAME,
            Label.PHONE,
            Label.URL,
            Label.IP_ADDRESS,
        ):
            return "contact"
        if self in CREDENTIAL_LABELS:
            return "credential"
        if self in (
            Label.CREDIT_CARD,
            Label.BANK_ACCOUNT,
            Label.ROUTING_NUMBER,
            Label.TAX_ID,
            Label.SSN,
            Label.PAYMENT_CODE,
            Label.TRANSACTION_ID,
            Label.SWIFT_CODE,
        ):
            return "finance"
        if self in (
            Label.GOVERNMENT_ID,
            Label.PASSPORT,
            Label.DRIVERS_LICENSE,
            Label.IMEI,
            Label.EMPLOYEE_ID,
            Label.CUSTOMER_ID,
            Label.IDENTIFIER,
        ):
            return "id"
        if self in (
            Label.MEDICAL_RECORD_NUMBER,
            Label.PATIENT_ID,
            Label.HEALTH_PLAN_ID,
            Label.PROVIDER_ID,
        ):
            return "healthcare"
        if self in (Label.DATE, Label.TIME, Label.AGE):
            return "temporal"
        if self in (
            Label.STREET_NAME,
            Label.BUILDING_NUMBER,
            Label.SECONDARY_ADDRESS,
            Label.CITY,
            Label.STATE,
            Label.ZIP_CODE,
            Label.STREET_ADDRESS,
            Label.LOCATION,
        ):
            return "address"
        if self == Label.ORG:
            return "org"
        return "other"

    @property
    def is_deterministic_only(self) -> bool:
        """Whether the label is identified exclusively through deterministic rules."""
        return self in CREDENTIAL_LABELS or self in (
            Label.CUSTOM,
            Label.IMEI,
            Label.EMPLOYEE_ID,
            Label.CUSTOMER_ID,
            Label.PATIENT_ID,
            Label.PAYMENT_CODE,
            Label.TRANSACTION_ID,
            Label.SWIFT_CODE,
            Label.MEDICAL_RECORD_NUMBER,
            Label.STREET_ADDRESS,
            Label.TIME,
        )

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


CREDENTIAL_LABELS = frozenset(
    {
        Label.API_KEY,
        Label.AUTH_TOKEN,
        Label.PASSWORD,
        Label.PRIVATE_KEY,
        Label.DATABASE_URI,
    }
)

# All available labels
ALL_LABELS: frozenset[Label] = frozenset(Label)

# Organizations are available through the additional English analyzer.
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
        confidence: Detector score. Fixed rules return 1.0, not a probability.
        source: CLI, local rule, Presidio or combined overlapping matches.
        start: 0-indexed character start position in original text.
        end: 0-indexed character end position (exclusive) in original text.
    """

    label: Label
    original: str = field(repr=False)
    placeholder: str
    confidence: float
    start: int
    end: int
    source: Literal["cli", "rule", "presidio", "combined"] = "cli"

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
            "source": self.source,
        }


@dataclass(frozen=True)
class RedactionOptions:
    """Set the CLI threshold, select labels and enable additional local detectors.

    Set include_age_statistics=True to include labeled averages, means and
    medians in AGE matches. An explicit label filter must still allow AGE.
    custom_terms masks exact, case-sensitive substrings under the CUSTOM label.
    """

    minimum_confidence: float = DEFAULT_MIN_SCORE
    labels: frozenset[Label] | None = None
    consistent_placeholders: bool = True
    profile: Literal["general", "healthcare", "finance"] = "general"
    high_recall: bool = False
    include_age_statistics: bool = False
    custom_terms: tuple[str, ...] = field(default=(), repr=False)
    max_chars: int | None = None

    def __post_init__(self) -> None:
        if not 0 <= self.minimum_confidence <= 1:
            raise ValueError("minimum_confidence must be between 0.0 and 1.0")
        if self.profile not in ("general", "healthcare", "finance"):
            raise ValueError("profile must be 'general', 'healthcare' or 'finance'")
        if not isinstance(self.high_recall, bool):
            raise TypeError("high_recall must be a boolean")
        if not isinstance(self.include_age_statistics, bool):
            raise TypeError("include_age_statistics must be a boolean")
        if self.max_chars is not None:
            if isinstance(self.max_chars, bool) or not isinstance(self.max_chars, int):
                raise TypeError("max_chars must be an integer")
            if self.max_chars < 1:
                raise ValueError("max_chars must be positive")
        if isinstance(self.custom_terms, (str, bytes)):
            raise TypeError("custom_terms must be a collection of strings")
        terms = tuple(self.custom_terms)
        for term in terms:
            if not isinstance(term, str):
                raise TypeError("each custom term must be a string")
            if not term.strip():
                raise ValueError("custom terms cannot be empty or whitespace")
        if terms:
            terms = tuple(dict.fromkeys(terms))
        object.__setattr__(self, "custom_terms", terms)
        if self.labels is None:
            labels = ALL_LABELS if self.high_recall else DEFAULT_LABELS
        else:
            labels = frozenset(Label.from_str(label) for label in self.labels)
        if Label.ORG in labels and not self.high_recall:
            raise ValueError("Detecting organizations requires high_recall=True")
        object.__setattr__(self, "labels", labels)

    def _check_text(self, text: str) -> None:
        if not isinstance(text, str):
            raise TypeError("text must be a string")
        if self.max_chars is not None and len(text) > self.max_chars:
            raise ValueError("Input exceeds max_chars")

    @cached_property
    def _term_index(self) -> Any:
        # Small lists are faster with str.find. A shared process cache would
        # keep private terms alive after their options have been discarded.
        if len(self.custom_terms) < 32:
            return None
        try:
            from ahocorasick_rs import AhoCorasick

            return AhoCorasick(self.custom_terms, store_patterns=False)
        except (ImportError, UnicodeEncodeError):
            # Python strings can contain isolated surrogates outside UTF-8.
            return None

    @cached_property
    def _term_groups(self) -> dict[tuple[str, int], set[str]]:
        """Share substring searches for dictionaries of similarly formatted IDs."""
        groups: dict[tuple[str, int], set[str]] = {}
        for term in self.custom_terms:
            # Bound the cost of hashing each candidate, even on repetitive input.
            if len(term) > 128:
                return {}
            groups.setdefault((term[:4], len(term)), set()).add(term)
            if len(groups) * 4 > len(self.custom_terms):
                return {}
        return groups

    def __getstate__(self) -> dict[str, Any]:
        """Keep serialized options portable between installations."""
        state = vars(self).copy()
        state.pop("_term_index", None)
        state.pop("_term_groups", None)
        return state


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
        if not isinstance(llm_reply, str):
            raise TypeError("llm_reply must be a string")
        if not self.items or "[" not in llm_reply:
            return llm_reply
        if len(self.items) == 1:
            item = self.items[0]
            if _TOKEN.fullmatch(item.placeholder):
                return llm_reply.replace(item.placeholder, item.original)
        mapping = {item.placeholder: item.original for item in self.items}

        def expand(match: re.Match[str]) -> str:
            token = match[0]
            return mapping.get(token, token)

        return _TOKEN.sub(expand, llm_reply)

    def summary(self) -> dict[str, Any]:
        """Return aggregate counts without original values or masked text."""
        characters = 0
        by_label: dict[str, int] = {}
        by_source: dict[str, int] = {}
        for item in self.items:
            characters += item.end - item.start
            label = item.label.value
            by_label[label] = by_label.get(label, 0) + 1
            by_source[item.source] = by_source.get(item.source, 0) + 1
        return {
            "detections": len(self.items),
            "characters_masked": characters,
            "by_label": by_label,
            "by_source": by_source,
        }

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
