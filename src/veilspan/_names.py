"""Names and usernames in labeled fields and personal introductions."""

from __future__ import annotations

import re
from collections.abc import Iterator

from ._spans import Span
from .models import Label

_KEY = re.compile(
    r"\b(?:(?P<first>(?:first|given)[ _-]?name)|"
    r"(?P<last>(?:last|family|sur)[ _-]?name)|"
    r"(?P<user>user[ _-]?name)|"
    r"(?P<role>(?:customer|patient|employee|applicant|contact|recipient|client)[_-]?name)|"
    r"(?P<full>(?:full[ _-]?)?name))\b"
    r"""["'*]{0,3}[ \t]{0,12}(?:[:=|][ \t*]{0,12}|is[ \t]+)["'\x60]?""",
    re.IGNORECASE,
)
_LABELS = {
    "first": Label.GIVEN_NAME,
    "last": Label.SURNAME,
    "full": Label.PERSON,
    "role": Label.PERSON,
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


# Require two capitalized parts after a personal cue. This expression is
# shared with the native prefilter and runs on the original text for offsets.
_INTRO = re.compile(
    r"\b(?:dear|hello|hi|i,|i am|i'm|my (?:friend|cousin|son|daughter)|(?:mr|mrs|ms|dr|prof)\.|"
    r"patient|student|passenger|applicant|petitioner|beneficiary|claimant|"
    r"member|signatory|account[ _-]holder|recipient|employee|customer|"
    r"borrower|policyholder|tenant|consignor|shipper|payee|payroll|onboarding|"
    r"(?:signed|submitted|approved|requested|filed|prepared|authored|referred|claim|dispute)[ \t]+by|"
    r"admission of|please contact|writing to refer|"
    r"(?:refund|order|appointment|report|reservation|pickup|lease|subsidy|"
    r"activation|connection|onboarding|settlement|kyc (?:review|check))[ \t]+for|"
    r"signature|sincerely|regards|yours truly)"
    r"(?:[ \t]{0,3}[:,=|][ \t]{0,8}|[ \t]{1,8})(?:\r?\n[ \t]{0,8})?",
    re.IGNORECASE,
)
try:
    from re2 import compile as _compile
except ImportError:
    _ASCII_INTRO = None
else:
    _ASCII_INTRO = _compile(b"(?i)" + _INTRO.pattern.encode("ascii"))
_NON_NAME = frozenset(
    [
        "account",
        "address",
        "admin",
        "appointment",
        "assistance",
        "bank",
        "billing",
        "card",
        "care",
        "center",
        "centre",
        "company",
        "customer",
        "date",
        "department",
        "desk",
        "details",
        "email",
        "first",
        "full",
        "group",
        "help",
        "hiring",
        "hospital",
        "human",
        "id",
        "information",
        "last",
        "manager",
        "marketing",
        "medical",
        "member",
        "name",
        "number",
        "office",
        "order",
        "patient",
        "phone",
        "portal",
        "project",
        "record",
        "records",
        "report",
        "request",
        "sales",
        "security",
        "service",
        "services",
        "social",
        "status",
        "street",
        "support",
        "system",
        "team",
        "user",
    ]
)


def _person(
    text: str, start: int, label: Label, *, contextual: bool = False
) -> Iterator[Span]:
    if title := _TITLE.match(text, start):
        start = title.end()
    end = pos = start
    parts = 0
    # Stop at prose or the next field. Keep the original case and offsets.
    for _ in range(6 if label == Label.PERSON else 1):
        part = _NAME.match(text, pos)
        if not part or text[part.end() : part.end() + 1] in (":", "=", "@"):
            break
        if part[0].lower() in _EMPTY:
            break
        if contextual and (
            part[0].lower() in _NON_NAME
            or (part[0].isupper() and not part[0].endswith("."))
        ):
            break
        if not part[0][0].islower() or label != Label.PERSON:
            end = part.end()
            parts += 1
        elif pos == start or part[0] not in _PARTICLES:
            break
        if text[part.end() : part.end() + 1] != " ":
            break
        pos = part.end() + 1
    if parts >= (2 if contextual else 1):
        yield Span(start, end, label)


def introduced_names(text: str) -> Iterator[Span]:
    # Only ASCII has identical byte and Python character coordinates.
    cues = (
        _ASCII_INTRO.finditer(text.encode("ascii"))
        if _ASCII_INTRO is not None and text.isascii()
        else _INTRO.finditer(text)
    )
    for cue in cues:
        yield from _person(text, cue.end(), Label.PERSON, contextual=True)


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
        yield from _person(text, start, label)
