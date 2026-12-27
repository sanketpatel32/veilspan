"""Deterministic local rules. All offsets refer to the unmodified input."""

from __future__ import annotations

import re
from collections.abc import Iterator
from ipaddress import ip_address

from ._addresses import address_spans
from ._ages import age_spans
from ._credentials import credential_spans
from ._dates import date_spans
from ._names import name_spans
from ._spans import Span, mask
from .models import CREDENTIAL_LABELS, Label, RedactionOptions, RedactionResult

_PREFIXES = {
    "MRN": Label.MEDICAL_RECORD_NUMBER,
    "MED": Label.MEDICAL_RECORD_NUMBER,
    "EMP": Label.EMPLOYEE_ID,
    "CUST": Label.CUSTOMER_ID,
    "CID": Label.CUSTOMER_ID,
}
_PREFIX_ID = re.compile(
    r"\b(?ai:(MRN|MED|EMP|CUST|CID))-?[0-9]{5,12}(?:-[A-Z0-9]{1,8})?\b(?!-\w)"
)


def _field(
    context: str, value: str = r"[A-Z0-9][A-Z0-9_-]{2,30}[A-Z0-9]"
) -> re.Pattern[str]:
    """Match just the value of a named field in prose, logs or simple JSON."""
    return re.compile(
        rf"\b(?:{context})\b"
        r"""["'*]{0,2}(?:[ \t]{0,8}[:=#.|][ \t*]{0,8}|[ \t]{1,8}(?:is )?)["'\x60]?"""
        rf"({value})(?![\w-])",
        re.IGNORECASE,
    )


_SUFFIX = r"[ _-]?(?:id|identifier|number|no)"
_GENERAL = (
    (
        Label.MEDICAL_RECORD_NUMBER,
        _field(r"mrn|medical(?:[ _-]record(?:" + _SUFFIX + r")?|" + _SUFFIX + r")"),
    ),
    (Label.EMPLOYEE_ID, _field(r"(?:employee|staff|personnel)" + _SUFFIX)),
    (Label.CUSTOMER_ID, _field(r"(?:customer|client)" + _SUFFIX)),
)
# Use field names as well as shape. Bare numbers and bare strings of letters
# and digits are ambiguous in logs, especially alongside amounts and SKUs.
_CARD_NO = r"(?:[ _-]card)?(?:[ _-](?:number|no))?"
_ID_FIELDS = (
    ("pan", Label.TAX_ID, _field("pan" + _CARD_NO, r"[A-Z]{5}\d{4}[A-Z]")),
    (
        "gst",
        Label.TAX_ID,
        _field(r"gst[ _-]?in", r"\d{2}[A-Z]{5}\d{4}[A-Z][A-Z0-9]{3}"),
    ),
    (
        "aadh",
        Label.GOVERNMENT_ID,
        _field("aadhaa?r" + _CARD_NO, r"\d{4}(?:[ -]?\d{4}){2}"),
    ),
    (
        "voter",
        Label.GOVERNMENT_ID,
        _field(r"voter[ _-]?(?:id|number)", r"[A-Z]{3}\d{7}"),
    ),
    (
        "passport",
        Label.PASSPORT,
        _field(r"passport(?:[ _-](?:id|number|no))?", r"[A-Z]\d{7}"),
    ),
    (
        "vehicle",
        Label.IDENTIFIER,
        _field(
            r"vehicle(?:[ _-](?:registration|reg|plate))?(?:[ _-](?:number|no))?",
            r"[A-Z]{2}[ -]?\d{2}[ -]?[A-Z]{1,3}[ -]?\d{4}",
        ),
    ),
    (
        "ifsc",
        Label.ROUTING_NUMBER,
        _field(r"ifsc(?:[ _-]code)?", r"[A-Z]{4}0[A-Z0-9]{6}"),
    ),
    (
        "upi",
        Label.BANK_ACCOUNT,
        _field(
            r"upi(?:[ _-]?(?:id|address|handle))?",
            r"[\w.+-]{2,64}@[a-z][a-z0-9]{1,30}(?!\.[a-z])",
        ),
    ),
    (
        "account",
        Label.CUSTOMER_ID,
        _field(
            r"account(?:[ _-]?(?:id|identifier))?",
            r"[A-Z]{2,20}[_-]\d{4,16}(?:[_-]\d{2,8})?",
        ),
    ),
)
_FIELD_CUES = {
    Label.MEDICAL_RECORD_NUMBER: ("mrn", "medical"),
    Label.EMPLOYEE_ID: ("employee", "staff", "personnel"),
    Label.CUSTOMER_ID: ("customer", "client"),
}
_PROFILES = {
    "general": (),
    "healthcare": (
        (
            Label.PATIENT_ID,
            _field(r"(?:patient|admission|encounter|accession)" + _SUFFIX),
        ),
        (
            Label.HEALTH_PLAN_ID,
            _field(
                r"(?:member|beneficiary|policy|claim|insurance|health[ _-]plan(?:[ _-]beneficiary)?)"
                + _SUFFIX
            ),
        ),
        (Label.PROVIDER_ID, _field(r"npi|provider" + _SUFFIX)),
    ),
    "finance": (
        (
            Label.BANK_ACCOUNT,
            _field(r"(?:bank[ _-])?(?:account|acct)(?:" + _SUFFIX + r")?"),
        ),
        (
            Label.ROUTING_NUMBER,
            _field(r"(?:aba[ _-])?routing(?:[ _-]number)?", r"\d{9}"),
        ),
        (
            Label.PAYMENT_CODE,
            _field(r"(?:card[ _-])?(?:cvv2?|cvc2?|pin|security[ _-]code)", r"\d{3,6}"),
        ),
        (
            Label.SWIFT_CODE,
            _field(
                r"(?:swift|bic|swift/bic)(?:[ _-]code)?",
                r"[A-Z]{6}[A-Z0-9]{2}(?:[A-Z0-9]{3})?",
            ),
        ),
        (
            Label.TRANSACTION_ID,
            _field(
                r"(?:transaction|payment|wire|invoice|loan|transfer)[ _-]?(?:id|number|ref(?:erence)?)"
            ),
        ),
        (Label.TAX_ID, _field(r"(?:tax[ _-]?(?:id|identification number)|tin|ein)")),
    ),
}
_EMAIL = re.compile(
    r"(?<![\w.%+-])[\w.%+-]{1,64}@(?:[\w-]{1,63}\.){1,12}[a-zA-Z]{2,63}\b"
)
_EXT = r"(?:[ \t]?(?:ext(?:ension)?\.?|x|#)[ \t]?[0-9]{1,6})?"
_PHONE = re.compile(
    r"(?<!\w)(?:(?:\+?1[ .-]?)?(?:\([0-9]{3}\) ?|[0-9]{3}[ .-])"
    rf"[0-9]{{3}}[ .-][0-9]{{4}}|\+[1-9][0-9]{{7,14}}){_EXT}\b",
    re.IGNORECASE,
)
_INTERNATIONAL = re.compile(
    r"(?<!\w)\+[1-9]\d{0,2}[ .-](?:\(\d{1,4}\)[ .-]?)?"
    rf"(?P<local>\d{{1,6}}(?:[ .-]\d{{2,6}}){{1,4}}){_EXT}\b",
    re.IGNORECASE,
)
_PHONE_FIELD = _field(
    r"phone|mobile|telephone|tel|cell|call|contact[ _-]number|(?:mobile|phone|cell)[ _-](?:number|no)",
    rf"\d{{10,11}}{_EXT}",
)
_SSN = re.compile(r"\b[0-9]{3}-[0-9]{2}-[0-9]{4}\b")
_IPV4 = re.compile(r"(?<![\w.])(?:[0-9]{1,3}\.){3}[0-9]{1,3}(?!\w|\.\d)")
_DOTTED = re.compile(r"\.[0-9]{1,3}\.")
_COLONS = re.compile(r":[0-9a-fA-F]{0,4}:")
_LONG_DIGITS = re.compile(r"[0-9][0-9]{9}")
_PHONE_TAIL = re.compile(r"[0-9][0-9][ .0-9-][0-9]{4}")
_DIGIT = re.compile(r"\d")
_SSN_MIDDLE = re.compile(r"-[0-9]{2}-")
_IPV6 = re.compile(
    r"(?<![\w:])(?=[\da-fA-F:]{0,4}:)[\da-fA-F:]{2,39}"
    r"(?:\.\d{1,3}\.\d{1,3}\.\d{1,3})?(?![\w:]|\.\d)"
)
_VERSION = re.compile(r"\b(?:version|build|release|v)[ :#=]{1,4}$", re.IGNORECASE)
# A leading character set lets the regex engine skip ordinary prose. Once
# the first character is consumed, (?<!\w.) checks the left word boundary.
_CARD = re.compile(r"[0-9](?<!\w.)(?:[ -]?[0-9]){12,18}(?!\w)")
_IBAN = re.compile(r"[A-Z](?<!\w.)[A-Z][0-9]{2}(?:[ -]?[A-Z0-9]){11,30}\b")
_TIME = re.compile(
    r"(?:(?<![\w:])|(?<=\dT))(?:[01]?\d|2[0-3]):[0-5]\d"
    r"(?::[0-5]\d(?:\.\d{1,9})?)?(?: ?[ap]\.?m|Z)?(?![\w:])",
    re.IGNORECASE,
)
_CLOCK = re.compile(r":\d\d")


def _iban_end(value: str) -> int | None:
    # A following uppercase word can resemble another block of the same IBAN.
    # Test only complete blocks, longest first, and stop at a valid checksum.
    ends = [i for i, char in enumerate(value) if char in " -"]
    for end in [len(value), *reversed(ends)]:
        compact = value[:end].replace(" ", "").replace("-", "")
        if len(compact) < 15:
            break
        rotated = compact[4:] + compact[:4]
        digits = "".join(str(int(char, 36)) for char in rotated)
        if int(digits) % 97 == 1:
            return end
    return None


def _valid_card(value: str) -> bool:
    digits = [int(c) for c in reversed(value) if c.isdigit()]
    if len(set(digits)) == 1:
        return False
    for i in range(1, len(digits), 2):
        d = digits[i] * 2
        digits[i] = d - 9 if d > 9 else d
    return sum(digits) % 10 == 0


def detect(text: str, options: RedactionOptions) -> Iterator[Span]:
    """Produce independent, possibly overlapping structured matches."""
    labels = options.labels
    assert labels is not None
    # Lowercase is only a cheap search index. Match on the original because
    # Unicode case conversion can change the length and invalidate offsets.
    lower = text.lower()
    if not CREDENTIAL_LABELS.isdisjoint(labels):
        yield from credential_spans(text, lower, labels)
    if "name" in lower:
        yield from name_spans(text, labels)
    if Label.EMAIL in labels and "@" in text:
        for m in _EMAIL.finditer(text):
            yield Span(*m.span(), Label.EMAIL)
    if Label.STREET_ADDRESS in labels:
        for start, end in address_spans(text, lower=lower):
            yield Span(start, end, Label.STREET_ADDRESS)
    if Label.AGE in labels:
        for start, end in age_spans(
            text,
            healthcare=options.profile == "healthcare",
            lower=lower,
            include_age_statistics=options.include_age_statistics,
        ):
            yield Span(start, end, Label.AGE)
    for label, pattern in (*_GENERAL, *_PROFILES[options.profile]):
        if label in labels:
            if label in _FIELD_CUES and not any(
                cue in lower for cue in _FIELD_CUES[label]
            ):
                continue
            for m in pattern.finditer(text):
                if label == Label.SWIFT_CODE or any(c.isdigit() for c in m[1]):
                    yield Span(*m.span(1), label)
    for cue, label, pattern in _ID_FIELDS:
        if cue in lower and label in labels:
            for m in pattern.finditer(text):
                yield Span(*m.span(1), label)
    if Label.IP_ADDRESS in labels and _COLONS.search(text):
        for m in _IPV6.finditer(text):
            if m[0] == "::" or m[0].count(":") < 2:
                continue
            try:
                ip_address(m[0])
            except ValueError:
                continue
            yield Span(*m.span(), Label.IP_ADDRESS)
    if not _DIGIT.search(text):
        return
    if any(prefix in lower for prefix in ("mrn", "med", "emp", "cust", "cid")):
        for m in _PREFIX_ID.finditer(text):
            yield Span(*m.span(), _PREFIXES[m[1].upper()])
    if Label.DATE in labels:
        yield from date_spans(text, lower)
    for label, pattern, possible in (
        (Label.TIME, _TIME, _CLOCK.search(text)),
        (Label.SSN, _SSN, _SSN_MIDDLE.search(text)),
        (Label.PHONE, _PHONE, _PHONE_TAIL.search(text)),
    ):
        if possible and label in labels:
            for m in pattern.finditer(text):
                yield Span(*m.span(), label)
    if Label.PHONE in labels:
        if "+" in text:
            for m in _INTERNATIONAL.finditer(text):
                digits = sum(c.isdecimal() for c in text[m.start() : m.end("local")])
                if 8 <= digits <= 15:
                    yield Span(*m.span(), Label.PHONE)
        if any(
            cue in lower
            for cue in ("phone", "mobile", "tel", "cell", "call", "contact")
        ) and _LONG_DIGITS.search(text):
            for m in _PHONE_FIELD.finditer(text):
                yield Span(*m.span(1), Label.PHONE)
    if Label.IP_ADDRESS in labels and _DOTTED.search(text):
        for m in _IPV4.finditer(text):
            if _VERSION.search(text[max(0, m.start() - 16) : m.start()]):
                continue
            try:
                ip_address(m[0])
            except ValueError:
                continue
            yield Span(*m.span(), Label.IP_ADDRESS)
    if Label.CREDIT_CARD in labels:
        for m in _CARD.finditer(text):
            if _valid_card(m[0]):
                yield Span(*m.span(), Label.CREDIT_CARD)
    if Label.BANK_ACCOUNT in labels:
        for m in _IBAN.finditer(text):
            end = _iban_end(m[0])
            if end:
                yield Span(m.start(), m.start() + end, Label.BANK_ACCOUNT)


def redact_structured(
    text: str, options: RedactionOptions | None = None
) -> RedactionResult:
    """Mask supported patterns without a model. Names and free-form PII can remain."""
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    options = options or RedactionOptions()
    if options.high_recall:
        raise ValueError("high_recall needs a Redact client")
    return mask(text, detect(text, options), options)
