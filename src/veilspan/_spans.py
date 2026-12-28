"""Merge independent detectors in original Unicode coordinates and mask once."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from operator import attrgetter
from typing import Literal

from .models import _TOKEN, Label, RedactionItem, RedactionOptions, RedactionResult

_PRIORITY = {"rule": 0, "cli": 1, "presidio": 2}
_START = attrgetter("start")
_FIRST_TOKEN = {label: f"[{label.value}_1]" for label in Label}


@dataclass(slots=True)
class Span:
    start: int
    end: int
    label: Label
    confidence: float = 1.0
    source: Literal["cli", "rule", "presidio", "combined"] = "rule"


def _merge(spans: list[Span]) -> Iterator[Span]:
    """Union overlapping matches. Adjacent entities keep distinct placeholders."""
    # Avoid allocating a tuple and negated end for every candidate.
    if len(spans) > 1:
        spans.sort(key=_START, reverse=True)
    current = None
    # Release consumed candidates as the result items take their place.
    while spans:
        span = spans.pop()
        # Resolve equal starts before merging. Popping visits ties in reverse
        # input order, so prefer the earlier detector on equal priority.
        while spans and spans[-1].start == span.start:
            other = spans.pop()
            if other.end > span.end or (
                other.end == span.end
                and _PRIORITY[other.source] <= _PRIORITY[span.source]
            ):
                span = other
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
    items: list[RedactionItem] = []
    masked = render(text, spans, options, items)
    return RedactionResult(text, masked, items)


def render(
    text: str,
    spans: Iterable[Span],
    options: RedactionOptions,
    items: list[RedactionItem] | None = None,
) -> str:
    """Filter before overlap resolution so disabled labels cannot enlarge a match."""
    allowed = options.labels
    assert allowed is not None
    selected = [s for s in spans if s.label in allowed]
    if not selected:
        return text

    if len(selected) == 1:
        span = selected[0]
        start, end, label = span.start, span.end, span.label
        if not 0 <= start < end <= len(text):
            raise ValueError("Detector returned an invalid character span")
        token = _FIRST_TOKEN[label]
        if token not in text:
            if items is not None:
                items.append(
                    RedactionItem(
                        label,
                        text[start:end],
                        token,
                        span.confidence,
                        start,
                        end,
                        span.source,
                    )
                )
            return text[:start] + token + text[end:]

    reserved = {m[0] for m in _TOKEN.finditer(text)} if "[" in text else ()
    counts: dict[Label, int] = {}
    reuse = options.consistent_placeholders and len(selected) > 1
    seen: dict[tuple[Label, str], RedactionItem | str] = {}
    parts: list[str] = []
    cursor = 0
    ordered = selected if len(selected) == 1 else _merge(selected)
    for span in ordered:
        start, end, label = span.start, span.end, span.label
        if not 0 <= start < end <= len(text):
            raise ValueError("Detector returned an invalid character span")
        original = text[start:end] if items is not None or reuse else ""
        previous = seen.get((label, original)) if reuse else None
        if previous is None:
            number = counts.get(label, 0)
            while True:
                number += 1
                token = f"[{label.value}_{number}]"
                if token not in reserved:
                    break
            counts[label] = number
        elif isinstance(previous, str):
            token = previous
        else:
            original, token = previous.original, previous.placeholder
        if items is not None:
            items.append(
                RedactionItem(
                    label, original, token, span.confidence, start, end, span.source
                )
            )
        if reuse and previous is None:
            seen[label, original] = items[-1] if items is not None else token
        parts.extend((text[cursor:start], token))
        cursor = end
    parts.append(text[cursor:])
    del seen, reserved
    return "".join(parts)
