"""Calendar dates and explicitly labeled short birth dates."""

from __future__ import annotations

import re
from collections.abc import Iterator
from datetime import date

from ._patterns import field_matches
from ._spans import Span
from .models import Label

# Accept both month-first and day-first forms. A four-digit year and an actual
# calendar date prevent version strings and impossible dates from matching.
_NUMERIC_HINT = re.compile(
    r"(?:19|20)[0-9]{2}[-/.][0-9]{1,2}[-/.]|[-/.][0-9]{1,2}[-/.](?:19|20)[0-9]{2}"
)
_VERSION_PREFIX = re.compile(
    r"\b(?:version|build|release|v)[ :#=]{1,4}$", re.IGNORECASE
)
_NUMERIC_DATE = re.compile(
    r"\b((?:19|20)[0-9]{2}|[0-9]{1,2})([-/.])([0-9]{1,2})\2"
    r"((?:19|20)[0-9]{2}|[0-9]{1,2})(?:\b|(?=T[0-9]{2}:))"
)
_MONTHS = [
    "jan",
    "feb",
    "mar",
    "apr",
    "may",
    "jun",
    "jul",
    "aug",
    "sep",
    "oct",
    "nov",
    "dec",
]
_MONTH = r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
_LONG_DATE = re.compile(
    rf"\b(?:({_MONTH})\.? +([0-9]{{1,2}})(?:st|nd|rd|th)?|"
    rf"([0-9]{{1,2}})(?:st|nd|rd|th)? +(?:(?:day +)?of +)?({_MONTH})\.?),? +((?:19|20)[0-9]{{2}})\b",
    re.IGNORECASE | re.ASCII,
)
# A birthday may omit a year or use a short one. Restrict ambiguous formats
# to birth fields so dates like "3/4" do not absorb ratios in ordinary text.
_BIRTH_CUES = ("birth", "born", "dob", "d.o", "do.b", "yob", "bday")
_BIRTH_KEY = (
    r"\b(?:d\.?o\.?b\.?|date[ _-]?of[ _-]?birth|birth[ _-]?(?:date|day|year)|"
    r"year[ _-]of[ _-]birth|yob|bday|born)"
)
_BIRTH_FIELD = re.compile(
    _BIRTH_KEY + r"""(?!\w)["'*]{0,3}[ \t]{0,64}"""
    r"""(?:[:=|][ \t*]{0,64})?(?:(?:is|was)[ \t]+)?(?:(?:on|in)[ \t]+)?["']?""",
    re.IGNORECASE,
)
_BIRTH_NUMERIC = re.compile(
    r"(?:(\d{4}|\d{1,2})([./-])(\d{1,2})(?:\2(\d{4}|\d{2}))?|"
    r"(\d{8})|((?:19|20)\d{2}))(?!\w|[./-]\d)"
)
_BIRTH_WRITTEN = re.compile(
    rf"(?:({_MONTH})\.?[ \t]+(\d{{1,2}})(?:st|nd|rd|th)?|"
    rf"(?:the[ \t]+)?(\d{{1,2}})(?:st|nd|rd|th)?[ \t]+(?:of[ \t]+)?({_MONTH}))"
    r"(?:\.?,?[ \t]+['’]?((?:19|20)\d{2}|\d{2}))?(?!\w|\.?,?[ \t]+\d)",
    re.IGNORECASE,
)
_BIRTH_MONTH = re.compile(
    rf"(?:{_MONTH}\.?|0?[1-9]|1[0-2])(?:[ \t]+|[./-])(?:19|20)\d{{2}}\b", re.IGNORECASE
)


def _valid_date(year: int, month: int, day: int) -> bool:
    try:
        date(year, month, day)
    except ValueError:
        return False
    return 1900 <= year <= 2099


def _birth_dates(text: str) -> Iterator[Span]:
    for field in _BIRTH_FIELD.finditer(text):
        start = field.end()
        if m := _BIRTH_WRITTEN.match(text, start):
            month = _MONTHS.index((m[1] or m[4])[:3].lower()) + 1
            # A missing year permits Feb 29. This reference year is only
            # used to check the calendar, never to infer a person's birth year.
            year = int(m[5] or "2000")
            if _valid_date(
                year + 2000 if year < 100 else year, month, int(m[2] or m[3])
            ):
                yield Span(*m.span(), Label.DATE)
        elif m := _BIRTH_MONTH.match(text, start):
            yield Span(*m.span(), Label.DATE)
        elif m := _BIRTH_NUMERIC.match(text, start):
            if m[6]:
                yield Span(*m.span(), Label.DATE)
                continue
            if m[5]:
                digits = m[5]
                if _valid_date(int(digits[:4]), int(digits[4:6]), int(digits[6:])):
                    yield Span(*m.span(), Label.DATE)
                    continue
                a, b, year = int(digits[:2]), int(digits[2:4]), int(digits[4:])
            elif len(m[1]) == 4:
                if m[4] and _valid_date(int(m[1]), int(m[3]), int(m[4])):
                    yield Span(*m.span(), Label.DATE)
                continue
            else:
                a, b = int(m[1]), int(m[3])
                year = int(m[4] or "2000")
                if m[4] and len(m[4]) == 2:
                    year += 2000
            if _valid_date(year, a, b) or _valid_date(year, b, a):
                yield Span(*m.span(), Label.DATE)


def _numeric_dates(text: str) -> Iterator[Span]:
    for m in _NUMERIC_DATE.finditer(text):
        if m[2] == "." and (
            (m.start() and text[m.start() - 1] == ".")
            or re.match(r"\.\d", text[m.end() : m.end() + 2])
            or _VERSION_PREFIX.search(text[max(0, m.start() - 16) : m.start()])
        ):
            continue
        if len(m[1]) == 4 and len(m[4]) <= 2:
            y, a, b = m[1], m[3], m[4]
        elif len(m[4]) == 4 and len(m[1]) <= 2:
            y, a, b = m[4], m[1], m[3]
            if int(a) > 12:
                a, b = b, a
        else:
            continue
        if _valid_date(int(y), int(a), int(b)):
            yield Span(*m.span(), Label.DATE)


def date_spans(text: str, lower: str) -> Iterator[Span]:
    if any(cue in lower for cue in _BIRTH_CUES):
        yield from _birth_dates(text)
    # Both ordinary date formats require a four-digit year in 1900–2099.
    if "19" not in text and "20" not in text:
        return
    if _NUMERIC_HINT.search(text):
        yield from _numeric_dates(text)
    if not any(month in lower for month in _MONTHS):
        return
    for m in field_matches(_LONG_DATE, text):
        pos = m.start(1) if m[1] else m.start(4)
        month = _MONTHS.index(text[pos : pos + 3].lower()) + 1
        if _valid_date(int(m[5]), month, int(m[2] or m[3])):
            yield Span(m.start(), m.end(), Label.DATE)
