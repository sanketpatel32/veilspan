"""Street lines, postal boxes and explicitly labeled address values."""

from __future__ import annotations

import re
from collections.abc import Iterator

from ._patterns import field_matches

# Require a building number, a name, and a street suffix. Avoid unbounded
# wildcards: street names can be embedded in very long single-line logs.
_WORD = r"(?:[^\W\d_][^\W_]{0,24}(?:[-’'][^\W_]{1,20})?|\d{1,4}(?:st|nd|rd|th)|St\.|[NSEW]\.)"
_SUFFIX = (
    r"street|st|road|rd|avenue|ave|boulevard|blvd|drive|dr|lane|ln|place|pl|"
    r"way|court|ct|circle|cir|terrace|ter|highway|hwy|parkway|pkwy|square|sq|"
    r"crescent|cres|close|trail|trl|loop|plaza|plz|alley|walk|gardens|grove|"
    r"row|mews|quay|pike|path|ridge|cove|crossing|heights|hills|point|pass|"
    r"tunnel|turnpike|view|valley|springs|park|junction|manor|estates|island|"
    r"highlands|terraces|gateway|mills?|creek|cross|expressway|"
    r"stravenue|centre|strand|village|nagar|marg|ganj|chowk|gali|"
    r"falls|mountains?|commons|orchard|pines|shoals|bluff|port|meadows"
)
_UNIT = r",?[ \t]{1,4}(?:(?:apt|apartment|suite|ste|unit|flat)\.?(?:[ \t]{1,3}#?|#)|#)[ \t]{0,2}[A-Z0-9-]{1,10}\b"
# Let the regex engine skip directly to a digit or the start of a PO box,
# then check the character before it. Keep the rest case-insensitive.
_ADDRESS = re.compile(
    r"[Pp\d](?<![\w./-].)(?i:"
    r"(?<=P)\.?[ \t]?O\.?[ \t]+box[ \t]+\d{1,8}\b|"
    r"(?<=\d)\d{0,5}[A-Z]?(?:-\d{1,6})?[ \t]{1,4}"
    rf"(?:{_WORD}[ \t]{{1,4}}){{1,5}}?(?:{_SUFFIX})\b"
    r"(?:[ \t](?:NW|NE|SW|SE|N|S|E|W)\b)?"
    rf"(?:\.?{_UNIT})?"
    r")"
)
# An Indian postal line need not have an English street suffix. Require the
# locality separator and six-digit PIN together, not just a number and words.
_LOCALITY = r"[A-Z][^\W_]{1,26}(?:[-’'][^\W_]{1,20})?"
_PIN_LINE = re.compile(
    r"\d(?<![\w./-].)\d{0,5}[A-Za-z]?(?:-\d{1,6})?[ \t]{1,4}"
    rf"{_LOCALITY}(?:[ \t]{{1,4}}(?:{_LOCALITY}|\d{{1,3}})){{0,4}},[ \t]{{1,4}}"
    rf"(?!Order\b|Invoice\b|Batch\b|Ref\b){_LOCALITY}(?:[ \t]{{1,4}}{_LOCALITY}){{0,3}}"
    r"[ \t,-]{1,4}[1-9]\d{5}(?![\w-])"
)
_PIN = re.compile(r"[ \t,-][1-9]\d{5}\b")

# A labeled field can contain a unit before the street or a postal code and
# locality after it. Restrict this broader match to explicit field boundaries
# or unambiguous residential phrases.
_FIELD = re.compile(
    r"""\b(?:(?:(?:street|home|billing|shipping|postal|mailing|delivery)[ _-])?"""
    r"""address(?:[ _-]line[ _-]?[12])?\b["'*]{0,3}[ \t]{0,6}(?:[:=|]|is\b)|"""
    r"""(?:lives?|resides?|residing)[ \t]+at\b)[ \t*"'_]{0,8}""",
    re.IGNORECASE,
)
_NON_POSTAL = re.compile(
    r"\b(?:e-?mail|ip[v46]*|mac|web|url|network|wallet)[ _-]+$", re.IGNORECASE
)
_STOP = re.compile(
    r"""[\r\n;|{}<>"*]|(?<!\bNo)(?<!\bP)(?<!\bO)\.(?=\s|$)|"""
    r""",[ \t]*(?=[\w /-]{1,32}[:=]|[*"]|\+?\d{2,4}[-(])|"""
    r"""[ \t]+(?:and|but|before|after|with|for|to|where|please|on|via|is|was|from|phone|email|tel|since|until|during|near|who|which|has|age|aged|dob)\b""",
    re.IGNORECASE,
)
_BUILDING = re.compile(
    r"(?:\d{1,6}(?:[A-Z]|-\d{1,6})?[, \t]|(?:unit|suite|flat|room|plot|apt|h\.?no|p\.?o\.?[ \t]*box)\.?[ #\t]*\d)",
    re.IGNORECASE,
)


def _address_fields(text: str, lower: str) -> Iterator[tuple[int, int]]:
    for key in field_matches(_FIELD, text, lower):
        if _NON_POSTAL.search(text[max(0, key.start() - 24) : key.start()]):
            continue
        start = key.end()
        # Never consume an arbitrary paragraph, the next form field or a new line.
        limit = min(len(text), start + 180)
        stop = _STOP.search(text, start, limit)
        if stop is None and limit < len(text):
            continue
        value = text[start : stop.start() if stop else limit].rstrip(" \t,.'")
        if (
            _BUILDING.match(value)
            and any(c.isalpha() for c in value)
            and "@" not in value
        ):
            yield start, start + len(value)


def address_spans(
    text: str, *, lower: str | None = None, check_streets: bool = True
) -> Iterator[tuple[int, int]]:
    """Yield candidates in source coordinates. Field and street hits can overlap."""
    if check_streets:
        for match in _ADDRESS.finditer(text):
            yield match.span()
    if "," in text and _PIN.search(text):
        for match in _PIN_LINE.finditer(text):
            yield match.span()
    if lower is None:
        lower = text.lower()
    if "address" in lower or "live" in lower or "resid" in lower:
        yield from _address_fields(text, lower)
