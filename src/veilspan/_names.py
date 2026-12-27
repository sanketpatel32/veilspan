"""Personal names and usernames in explicitly labeled fields."""

from __future__ import annotations

import re
from collections.abc import Iterator

from ._spans import Span
from .models import Label

_KEY = re.compile(
    r"\b(?:(?P<first>(?:first|given)[ _-]?name)|"
    r"(?P<last>(?:last|family|sur)[ _-]?name)|"
    r"(?P<user>user[ _-]?name)|(?P<full>(?:full[ _-]?)?name))\b"
    r"""["'*]{0,3}[ \t]{0,12}(?:[:=|][ \t*]{0,12}|is[ \t]+)["'\x60]?""",
    re.IGNORECASE,
)
_LABELS = {
    "first": Label.GIVEN_NAME,
    "last": Label.SURNAME,
    "full": Label.PERSON,
    "user": Label.USERNAME,
}
_PERSON_CUE = re.compile(
    r"\b(?:my|his|her|your|their|patient|employee|member|applicant|customer|client|contact)"
    r"(?:['’]s)?[ \t]+$",
    re.IGNORECASE,
)
_NAME = re.compile(r"(?:[^\W\d_]\.|[^\W\d_]{1,36}(?:[-’'][^\W\d_]{1,24}){0,2})(?!\w)")
_USERNAME = re.compile(r"@?[\w-]+(?:\.[\w-]+)*(?![\w@-]|\.[\w-])")
_PARTICLES = {"da", "de", "del", "der", "di", "dos", "la", "van", "von"}
_TITLE = re.compile(r"(?:mr|mrs|ms|dr|prof)\.[ \t]+", re.IGNORECASE)
_EMPTY = {
    "none",
    "unknown",
    "redacted",
    "anonymous",
    "null",
    "undefined",
    "pending",
    "not",
    "unavailable",
    "required",
    "missing",
}


def name_spans(text: str, labels: frozenset[Label]) -> Iterator[Span]:
    for key in _KEY.finditer(text):
        assert key.lastgroup
        label = _LABELS[key.lastgroup]
        if label not in labels:
            continue
        start = key.end()
        if label == Label.USERNAME:
            user = _USERNAME.match(text, start)
            if user and user[0].lower() not in _EMPTY:
                yield Span(*user.span(), label)
            continue
        # A "file name" or "company name" is not a personal name.
        if key["full"]:
            prefix = text[max(0, key.start() - 36) : key.start()]
            if prefix.rstrip(" \t*")[-1:].isalpha() and not _PERSON_CUE.search(prefix):
                continue
        if title := _TITLE.match(text, start):
            start = title.end()
        end = start
        pos = start
        # Stop at prose or the next field. Keep the original case and offsets.
        for _ in range(6 if label == Label.PERSON else 1):
            part = _NAME.match(text, pos)
            if not part or text[part.end() : part.end() + 1] in (":", "=", "@"):
                break
            if part[0].lower() in _EMPTY:
                break
            if not part[0][0].islower() or label != Label.PERSON:
                end = part.end()
            elif pos == start or part[0] not in _PARTICLES:
                break
            if text[part.end() : part.end() + 1] != " ":
                break
            pos = part.end() + 1
        if end > start:
            yield Span(start, end, label)
