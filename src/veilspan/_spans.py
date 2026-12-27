"""Merge independent detectors in original Unicode coordinates and mask once."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from typing import Literal

from .models import _TOKEN, Label, RedactionItem, RedactionOptions, RedactionResult

_PRIORITY = {"rule": 0, "cli": 1, "presidio": 2}


@dataclass(frozen=True, slots=True)
class Span:
    start: int
    end: int
    label: Label
    confidence: float = 1.0
    source: Literal["cli", "rule", "presidio", "combined"] = "rule"


def _merge(spans: list[Span]) -> Iterator[Span]:
    """Union overlapping matches. Adjacent entities keep distinct placeholders."""
    # Favor a specific rule over a generic CLI or Presidio label on an exact tie.
    spans.sort(key=lambda s: (s.start, -s.end, _PRIORITY[s.source]))
    current = None
    for span in spans:
        if current is None or span.start >= current.end:
            if current is not None:
                yield current
            current = span
        elif span.end > current.end:
            # Neither span covers the whole region. Never expose a crossing tail.
            current = Span(
                current.start,
                span.end,
                current.label,
                min(current.confidence, span.confidence),
                "combined",
            )
    if current is not None:
        yield current


def mask(
    text: str, spans: Iterable[Span], options: RedactionOptions
) -> RedactionResult:
    """Filter before overlap resolution so disabled labels cannot enlarge a match."""
    allowed = options.labels
    assert allowed is not None
    selected = [s for s in spans if s.label in allowed]
    if not selected:
        return RedactionResult(text, text)

    reserved = set(_TOKEN.findall(text)) if "[" in text else set()
    counts: Counter[Label] = Counter()
    seen: dict[tuple[Label, str], str] = {}
    parts: list[str] = []
    items: list[RedactionItem] = []
    cursor = 0
    for span in _merge(selected):
        start, end, label = span.start, span.end, span.label
        if not 0 <= start < end <= len(text):
            raise ValueError("Detector returned an invalid character span")
        original = text[start:end]
        key = label, original
        if not options.consistent_placeholders or key not in seen:
            while True:
                counts[label] += 1
                token = f"[{label.value}_{counts[label]}]"
                if token not in reserved:
                    break
            seen[key] = token
        parts.extend((text[cursor:start], seen[key]))
        items.append(
            RedactionItem(
                label, original, seen[key], span.confidence, start, end, span.source
            )
        )
        cursor = end
    parts.append(text[cursor:])
    return RedactionResult(text, "".join(parts), items)
