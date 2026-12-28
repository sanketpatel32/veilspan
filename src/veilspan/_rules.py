"""Deterministic local rules. All offsets refer to the unmodified input."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Iterator
from ipaddress import IPv6Address

from ._addresses import address_spans
from ._ages import age_spans
from ._credentials import credential_spans
from ._dates import _VERSION_PREFIX, date_spans
from ._names import _INTRO, introduced_names, name_spans
from ._patterns import compile_rule
from ._spans import Span, render
from .models import (
    ALL_LABELS,
    CREDENTIAL_LABELS,
    DEFAULT_LABELS,
    Label,
    RedactionItem,
    RedactionOptions,
    RedactionResult,
)

_DEFAULT_OPTIONS = RedactionOptions()
_NO_RULE_CUES = frozenset({"digit"})
_NO_HITS: frozenset[str] = frozenset()
_CREDENTIAL_HINTS = frozenset({"credential", "credential_field", "credential_prefix"})
_TERM_WINDOW = 65536
_SURROGATE = re.compile(r"[\ud800-\udfff]")
# Python accepts non-ASCII decimal digits and four extra letters for
# case-insensitive [a-z]. RE2's ASCII classes cannot screen these safely.
_UNSAFE_HINTS = re.compile(r"[^\D0-9]|[İıſK\ud800-\udfff]")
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
_ACCOUNT_CODE = re.compile(
    r"\b(?ai:acct|account|cust|customer|profile|policy|member)_[0-9]{4,16}_[0-9]{2,8}\b(?!-\w)"
)


def _field(context: str, value: str = r"[A-Z0-9][A-Z0-9_-]{2,30}[A-Z0-9]") -> str:
    """Match just the value of a named field in prose, logs or simple JSON."""
    return (
        rf"\b(?:{context})\b"
        r"""["'*]{0,2}(?:[ \t]{0,8}[:=#.|][ \t*]{0,8}|[ \t]{1,8}(?:is )?)["'\x60]?"""
        rf"({value})(?![\w-])"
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
    (
        "account",
        Label.BANK_ACCOUNT,
        _field(
            r"account[ _-]?number", r"[A-Z]{0,3}[0-9](?:[ -]?[0-9]){5,19}(?![./]\d)"
        ),
    ),
    (
        "routing",
        Label.ROUTING_NUMBER,
        _field(
            r"""(?:(?:bank|aba)[ _-]routing[ _-]?number|routing[ _-]?number(?=["'* \t]{0,10}[:=|]))""",
            r"[0-9]{9}(?![./]\d)",
        ),
    ),
    ("ssn", Label.SSN, _field(r"ssn", r"[0-9]{3} ?[0-9]{2} ?[0-9]{4}")),
    (
        "social",
        Label.SSN,
        _field(
            r"social[ _-]security[ _-](?:number|no)", r"[0-9]{3} ?[0-9]{2} ?[0-9]{4}"
        ),
    ),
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
_GENERAL_CUES = {
    Label.MEDICAL_RECORD_NUMBER: ("mrn", "medical"),
    Label.EMPLOYEE_ID: ("employee", "staff", "personnel"),
    Label.CUSTOMER_ID: ("customer", "client"),
}
_PROFILE_CUES = {
    Label.PATIENT_ID: ("patient", "admission", "encounter", "accession"),
    Label.HEALTH_PLAN_ID: (
        "member",
        "beneficiary",
        "policy",
        "claim",
        "insurance",
        "plan",
    ),
    Label.PROVIDER_ID: ("npi", "provider"),
    Label.BANK_ACCOUNT: ("account", "acct"),
    Label.ROUTING_NUMBER: ("routing",),
    Label.PAYMENT_CODE: ("cvv", "cvc", "pin", "security"),
    Label.SWIFT_CODE: ("swift", "bic"),
    Label.TRANSACTION_ID: (
        "transaction",
        "payment",
        "wire",
        "invoice",
        "loan",
        "transfer",
    ),
    Label.TAX_ID: ("tax", "tin", "ein"),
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
# Require a link cue, a personal path or a parameterized document link.
# The credential rules handle keys in otherwise unlabeled site-root queries.
_WEB_LINK = re.compile(
    r"""\bhttps?://(?:[a-z0-9-]{1,63}\.)+[a-z]{2,63}(?::[0-9]{1,5})?"""
    r"""(?![\w-]|\.\w|:\d)(?P<path>[/#?][^\s<>"'{}\x60]*)?""",
    re.IGNORECASE,
)
_LINK_CUE = re.compile(
    r"\b(?:url|website|homepage|site|profile|link|page|visit)\b[^\r\n.!?]{0,24}$",
    re.IGNORECASE,
)
_PRIVATE_PATH = re.compile(
    r"/(?:accounts?|profiles?|users?|members?|people|in|reset|invite|orders?|tickets?|docs?|documents?|share)/|"
    r"^/[^?#\s]+[?#@]",
    re.IGNORECASE,
)
_EXT = r"(?:[ \t]?(?:ext(?:ension)?\.?|x|#)[ \t]?[0-9]{1,6})?"
_PHONE_BODY = (
    r"(?:(?:\+?1[ .-]?)?(?:\([0-9]{3}\) ?|[0-9]{3}[ .-])"
    r"[0-9]{3}[ .-][0-9]{4}|\+[1-9][0-9]{7,14})"
)
_PHONE = re.compile(rf"(?<!\w){_PHONE_BODY}{_EXT}\b", re.IGNORECASE)
# Start with a literal or character class so the regex engine can skip prose.
# The lookbehind checks the boundary before the character we just consumed.
_INTERNATIONAL = re.compile(
    r"\+(?<!\w\+)[1-9]\d{0,2}[ .-](?:\(\d{1,4}\)[ .-]?)?"
    rf"(?P<local>\d{{1,6}}(?:[ .-]\d{{2,6}}){{1,4}}){_EXT}\b",
    re.IGNORECASE,
)
_PHONE_FIELD = _field(
    r"phone|mobile|telephone|tel|cell|call|contact[ _-]number|(?:mobile|phone|cell)[ _-](?:number|no)",
    rf"\d{{10,11}}{_EXT}",
)
_SSN = re.compile(r"[0-9](?<!\w.)[0-9]{2}-[0-9]{2}-[0-9]{4}\b")
_IPV4 = re.compile(r"[0-9](?<![\w.].)[0-9]{0,2}(?:\.[0-9]{1,3}){3}(?!\w|\.\d)")
# Validate all four octets in the regex engine. Do not accept leading zeroes
# or shorten an invalid octet into a different valid address.
_OCTET = r"(?:25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9]?[0-9])"
_VALID_IPV4 = re.compile(rf"{_OCTET}(?:\.{_OCTET}){{3}}")
_DOTTED = re.compile(r"\.[0-9]{1,3}\.")
# Uncompressed IPv6 always has at least three colons, even with an IPv4 tail.
_COLONS = re.compile(r":[0-9a-fA-F]{1,4}:[0-9a-fA-F]{1,4}:")
_LONG_DIGITS = re.compile(r"[0-9][0-9]{9}")
_PHONE_TAIL = re.compile(r"[0-9][0-9][ .0-9-][0-9]{4}")
_DIGIT = re.compile(r"\d")
_SSN_TAIL = re.compile(r"-[0-9]{2}-[0-9]{4}")
_IPV6 = re.compile(
    r"(?<![\w:])(?=[\da-fA-F:]{0,4}:)[\da-fA-F:]{2,39}"
    r"(?:\.\d{1,3}\.\d{1,3}\.\d{1,3})?(?![\w:]|\.\d)"
)
_CARD = re.compile(r"[0-9](?<!\w.)(?:[ -]?[0-9]){12,18}(?!\w)")
# A mistyped card in an explicit payment field is still sensitive. Keep
# checksum validation for bare numbers and unrelated fields such as gift IDs.
_CARD_FIELD = re.compile(
    r"\b(?:(?:credit|debit|payment)[ _-]?card(?:[ _-]?(?:number|no))?|card[ _-]?(?:number|no))"
    r"""(?:["'*]{0,3}[ \t]{0,8}[:=#.,|][ \t*]{0,8}|[ \t]{1,8}(?:is |of )?)["']?$""",
    re.IGNORECASE,
)
_IBAN = re.compile(r"[A-Z](?<!\w.)[A-Z][0-9]{2}(?:[ -]?[A-Z0-9]){11,30}\b")
# Accept the first hour digit at a word boundary or after an ISO date's T.
# Only 0, 1 and 2 can start two-digit hours, and the last hour is 23.
_TIME = re.compile(
    r"\d(?:(?<![\w:]\d)|(?<=\dT\d))(?:(?<=[01])\d|(?<=2)[0-3])?:[0-5]\d"
    r"(?::[0-5]\d(?:\.\d{1,9})?)?(?: ?[ap]\.?m|Z)?(?![\w:])",
    re.IGNORECASE,
)
_CLOCK = re.compile(r":\d\d")


def _build_filter() -> Callable[[str], set[str] | frozenset[str] | None] | None:
    """Check necessary conditions in one C++ pass. Python still verifies every hit."""
    try:
        from re2 import Set
    except ImportError:
        return None

    from . import _credentials
    from ._addresses import _FIELD as address_field
    from ._addresses import _PIN
    from ._addresses import _SUFFIX as streets
    from ._ages import (
        _CLINICAL_HINT,
        _DECADE,
        _DECADE_LEAD,
        _ONE,
        _PERSON_LEAD,
        _TEEN,
        _TENS,
    )
    from ._dates import _BIRTH_KEY, _MONTH, _NUMERIC_HINT
    from ._names import _KEY

    def literals(words: Iterable[str]) -> str:
        return "|".join(re.escape(word.lower()) for word in words)

    # These patterns may overmatch. Every alternative in a gated detector
    # must have a cue here, including fields without an ordinary street suffix.
    hints = {
        "name": _KEY.pattern,
        "intro": _INTRO.pattern,
        "account": r"_\d{4,16}_\d{2}",
        "digit": _DIGIT.pattern,
        "ipv4": _DOTTED.pattern,
        "ipv6": r"::|" + _COLONS.pattern,
        "time": r"\d:[0-5]\d",
        "ssn": _SSN_TAIL.pattern,
        "credential": r"bearer|basic|cookie|://|private key-----",
        "credential_field": _credentials._FIELD.pattern,
        "credential_prefix": literals(_credentials._PREFIX_CUES),
        "age": r"(?:^|[^a-z0-9]|patient|child|applicant|member|user)age|"
        + rf"yo\b|year|month|{_CLINICAL_HINT.pattern}|"
        + r"\b(?:olds?|young|birthday)\b|y/o|y\.o",
        "person_age": rf"{_PERSON_LEAD}(?:\d|zero|{_ONE}|{_TEEN}|{_TENS})|{_DECADE_LEAD}(?:{_DECADE})",
        "street": rf"box|[ \t](?:{streets})\b",
        "address": address_field.pattern + "|" + _PIN.pattern,
        "date": _NUMERIC_HINT.pattern + r"|\b" + _MONTH + r"\b|" + _BIRTH_KEY,
        "phone": _PHONE_BODY,
        "phone_field": _LONG_DIGITS.pattern,
        "international": r"\+[1-9]\d{0,2}[ .-]",
        "card": r"\d(?:[ -]?\d){12}",
        "iban": r"[a-z]{2}\d{2}(?:[ -]?[a-z0-9]){11}",
        "prefix": rf"(?:{literals(_PREFIXES)})-?\d{{5}}",
        "fields": r"\b(?:mrn|medical|(?:employee|staff|personnel|customer|client)"
        + _SUFFIX
        + r"\b|(?:bank|aba)[ _-]routing|"
        + literals(cue for cue, _, _ in _ID_FIELDS)
        + ")",
    }
    matcher = Set.SearchSet()
    # A missing end-of-input hit means the scan was inconclusive. Run all
    # rules in that case, just as we do without RE2.
    complete = matcher.Add(r"\z")
    keys = {}
    for key, pattern in hints.items():
        pattern = f"(?i:{pattern})"
        if key == "intro":
            # Leave non-ASCII names and titles to the Python verifier.
            pattern += r"(?:[A-Z][A-Za-z.'-]* |[A-Za-z.'-]*[^\x00-\x7f]|(?i:(?:mr|mrs|ms|dr|prof)\.[ \t]))"
        keys[matcher.Add(pattern)] = key
    matcher.Compile()

    digit = next(index for index, key in keys.items() if key == "digit")

    def match(text: str) -> set[str] | frozenset[str] | None:
        hits = matcher.Match(text)
        if not hits or complete not in hits:
            return None
        if len(hits) == 1:
            return _NO_HITS
        if len(hits) == 2 and digit in hits:
            return _NO_RULE_CUES
        return {keys[i] for i in hits if i != complete}

    return match


_prefilter = _build_filter()

_IBAN_DIGITS = str.maketrans({ord("A") + i: str(i + 10) for i in range(26)})
_DIGIT_VALUES = bytes.maketrans(b"0123456789", bytes(range(10)))
_LUHN_DOUBLE = bytes.maketrans(bytes(range(10)), bytes((0, 2, 4, 6, 8, 1, 3, 5, 7, 9)))


def _iban_end(value: str) -> int | None:
    # A following uppercase word can resemble another block of the same IBAN.
    # Test only complete blocks, longest first, and stop at a valid checksum.
    ends = [i for i, char in enumerate(value) if char in " -"]
    for end in [len(value), *reversed(ends)]:
        compact = value[:end].replace(" ", "").replace("-", "")
        if len(compact) < 15:
            break
        rotated = compact[4:] + compact[:4]
        digits = rotated.translate(_IBAN_DIGITS)
        if int(digits) % 97 == 1:
            return end
    return None


def _valid_card(value: str) -> bool:
    # _CARD accepts ASCII digits with optional spaces or hyphens.
    digits = value.encode("ascii").translate(_DIGIT_VALUES, b" -")
    if digits.count(digits[0]) == len(digits):
        return False
    return (sum(digits[::-2]) + sum(digits[-2::-2].translate(_LUHN_DOUBLE))) % 10 == 0


def _custom_spans(text: str, options: RedactionOptions) -> Iterator[Span]:
    index = options._term_index
    if index is not None and (text.isascii() or not _SURROGATE.search(text)):
        # The Rust binding materializes a list per search. Read far enough
        # past each window to cover crossing terms, emitting each start once.
        overlap = (
            max(map(len, options.custom_terms)) - 1 if len(text) > _TERM_WINDOW else 0
        )
        step = max(_TERM_WINDOW, overlap)
        for base in range(0, len(text), step):
            block = text[base : base + step + overlap]
            for _, start, end in index.find_matches_as_indexes(block, overlapping=True):
                if start < step:
                    yield Span(base + start, base + end, Label.CUSTOM)
        return
    # When a prefix fills most of the input, C-level literal searches are
    # cheaper than slicing and hashing a candidate at almost every character.
    if (
        len(options.custom_terms) >= 32
        and (groups := options._term_groups)
        and (
            len(text) < 256
            or all(text.count(p) * len(p) * 2 <= len(text) for p, _ in groups)
        )
    ):
        for (prefix, width), terms in groups.items():
            start = text.find(prefix)
            while start != -1:
                end = start + width
                if text[start:end] in terms:
                    yield Span(start, end, Label.CUSTOM)
                start = text.find(prefix, start + 1)
        return
    for term in options.custom_terms:
        start = text.find(term)
        while start != -1:
            yield Span(start, start + len(term), Label.CUSTOM)
            # Include overlaps so repeated substrings cannot expose a tail.
            start = text.find(term, start + 1)


def _scan(
    text: str, options: RedactionOptions
) -> tuple[set[str] | frozenset[str] | None, bool]:
    """Return candidate rules and whether only the email rule can match."""
    labels = options.labels
    assert labels is not None
    # Native hints are booleans, never byte offsets. A word boundary next
    # to an ASCII keyword can overmatch in RE2. Python checks the original.
    hints = None
    if (
        _prefilter
        and (labels is DEFAULT_LABELS or labels is ALL_LABELS)
        and (text.isascii() or not _UNSAFE_HINTS.search(text))
    ):
        hints = _prefilter(text)
    # A plain number cannot trigger a rule on its own. In the general
    # profile the only remaining check without a cue is an email address.
    email_only = (len(labels) == 1 and Label.EMAIL in labels) or (
        hints is not None and options.profile == "general" and hints <= _NO_RULE_CUES
    )
    return hints, email_only


def detect(text: str, options: RedactionOptions) -> Iterator[Span]:
    """Produce independent, possibly overlapping structured matches."""
    return _detect(text, options, *_scan(text, options))


def _detect(
    text: str,
    options: RedactionOptions,
    hints: set[str] | frozenset[str] | None,
    email_only: bool,
) -> Iterator[Span]:
    labels = options.labels
    if not labels or not text:
        return
    if options.custom_terms and Label.CUSTOM in labels:
        yield from _custom_spans(text, options)
        if len(labels) == 1:
            return
    if email_only:
        if "@" in text:
            for m in _EMAIL.finditer(text):
                yield Span(*m.span(), Label.EMAIL)
        return
    # Unicode case conversion can change the length, so all character
    # offsets come from the original, never this search index.
    lower = text.lower()
    if (
        hints is None or not _CREDENTIAL_HINTS.isdisjoint(hints)
    ) and not CREDENTIAL_LABELS.isdisjoint(labels):
        yield from credential_spans(text, lower, labels, hints=hints)
    if "name" in lower and (hints is None or "name" in hints):
        yield from name_spans(text, labels, lower)
    if (hints is None or "intro" in hints) and Label.PERSON in labels:
        yield from introduced_names(text, lower)
    if Label.EMAIL in labels and "@" in text:
        for m in _EMAIL.finditer(text):
            yield Span(*m.span(), Label.EMAIL)
    if Label.URL in labels and "://" in text:
        for m in _WEB_LINK.finditer(text):
            if not _PRIVATE_PATH.search(m["path"] or "") and not _LINK_CUE.search(
                text[max(0, m.start() - 40) : m.start()]
            ):
                continue
            link = m[0].rstrip(".,;:!?]}")
            if link.endswith(")"):
                excess = min(
                    len(link) - len(link.rstrip(")")), link.count(")") - link.count("(")
                )
                if excess > 0:
                    link = link[:-excess]
            yield Span(m.start(), m.start() + len(link), Label.URL)
    has_digit = (
        "digit" in hints if hints is not None else _DIGIT.search(text) is not None
    )
    if (
        has_digit
        and Label.STREET_ADDRESS in labels
        and (hints is None or "street" in hints or "address" in hints)
    ):
        for start, end in address_spans(
            text, lower=lower, check_streets=hints is None or "street" in hints
        ):
            yield Span(start, end, Label.STREET_ADDRESS)
    if (
        hints is None or "age" in hints or "person_age" in hints
    ) and Label.AGE in labels:
        for start, end in age_spans(
            text,
            healthcare=options.profile == "healthcare",
            lower=lower,
            include_age_statistics=options.include_age_statistics,
            check_person=hints is None or "person_age" in hints,
        ):
            yield Span(start, end, Label.AGE)
    fields = hints is None or "fields" in hints
    if fields and has_digit:
        for label, pattern in _GENERAL:
            if label in labels and any(cue in lower for cue in _GENERAL_CUES[label]):
                for m in compile_rule(pattern).finditer(text):
                    if any(c.isdigit() for c in m[1]):
                        yield Span(*m.span(1), label)
    if options.profile != "general":
        # For unusual Unicode case folds, rely on re.IGNORECASE alone.
        check_cues = hints is not None or text.isascii()
        for label, pattern in _PROFILES[options.profile]:
            if label not in labels or (not has_digit and label != Label.SWIFT_CODE):
                continue
            if check_cues and not any(cue in lower for cue in _PROFILE_CUES[label]):
                continue
            for m in compile_rule(pattern).finditer(text):
                if label == Label.SWIFT_CODE or any(c.isdigit() for c in m[1]):
                    yield Span(*m.span(1), label)
    if fields:
        for cue, label, pattern in _ID_FIELDS:
            if label in labels and cue in lower:
                for m in compile_rule(pattern).finditer(text):
                    yield Span(*m.span(1), label)
    if Label.IP_ADDRESS in labels and (
        "ipv6" in hints if hints is not None else "::" in text or _COLONS.search(text)
    ):
        for m in _IPV6.finditer(text):
            if m[0] == "::" or m[0].count(":") < 2:
                continue
            try:
                IPv6Address(m[0])
            except ValueError:
                continue
            yield Span(*m.span(), Label.IP_ADDRESS)
    if not has_digit:
        return
    if Label.CUSTOMER_ID in labels and (
        "account" in hints if hints is not None else "_" in text
    ):
        for m in _ACCOUNT_CODE.finditer(text):
            yield Span(*m.span(), Label.CUSTOMER_ID)
    if (
        (hints is None or "prefix" in hints)
        and not labels.isdisjoint(_PREFIXES.values())
        and any(prefix in lower for prefix in ("mrn", "med", "emp", "cust", "cid"))
    ):
        for m in _PREFIX_ID.finditer(text):
            yield Span(*m.span(), _PREFIXES[m[1].upper()])
    if (hints is None or "date" in hints) and Label.DATE in labels:
        yield from date_spans(text, lower)
    if Label.TIME in labels and (
        "time" in hints if hints is not None else _CLOCK.search(text)
    ):
        for m in _TIME.finditer(text):
            yield Span(*m.span(), Label.TIME)
    if Label.SSN in labels and (
        "ssn" in hints if hints is not None else _SSN_TAIL.search(text)
    ):
        for m in _SSN.finditer(text):
            yield Span(*m.span(), Label.SSN)
    if Label.PHONE in labels:
        phone = "phone" in hints if hints is not None else _PHONE_TAIL.search(text)
        international = "international" in hints if hints is not None else "+" in text
        if phone:
            for m in _PHONE.finditer(text):
                yield Span(*m.span(), Label.PHONE)
        if international:
            for m in _INTERNATIONAL.finditer(text):
                digits = sum(c.isdecimal() for c in text[m.start() : m.end("local")])
                if 8 <= digits <= 15:
                    yield Span(*m.span(), Label.PHONE)
        if (
            (hints is None or "phone_field" in hints)
            and any(
                cue in lower
                for cue in ("phone", "mobile", "tel", "cell", "call", "contact")
            )
            and _LONG_DIGITS.search(text)
        ):
            for m in compile_rule(_PHONE_FIELD).finditer(text):
                yield Span(*m.span(1), Label.PHONE)
    if Label.IP_ADDRESS in labels and (
        "ipv4" in hints if hints is not None else _DOTTED.search(text)
    ):
        for m in _IPV4.finditer(text):
            if _VERSION_PREFIX.search(text[max(0, m.start() - 16) : m.start()]):
                continue
            if _VALID_IPV4.fullmatch(text, m.start(), m.end()):
                yield Span(*m.span(), Label.IP_ADDRESS)
    if (hints is None or "card" in hints) and Label.CREDIT_CARD in labels:
        for m in _CARD.finditer(text):
            if _valid_card(m[0]) or (
                "card" in lower
                and _CARD_FIELD.search(text[max(0, m.start() - 64) : m.start()])
                and not re.match(r"[-. ]\d", text[m.end() : m.end() + 2])
            ):
                yield Span(*m.span(), Label.CREDIT_CARD)
    if (hints is None or "iban" in hints) and Label.BANK_ACCOUNT in labels:
        for m in _IBAN.finditer(text):
            length = _iban_end(m[0])
            if length:
                yield Span(m.start(), m.start() + length, Label.BANK_ACCOUNT)


def _structured_options(
    text: str, options: RedactionOptions | None
) -> RedactionOptions:
    options = options or _DEFAULT_OPTIONS
    options._check_text(text)
    if options.high_recall:
        raise ValueError("high_recall needs a Redact client")
    return options


def redact_text(text: str, options: RedactionOptions | None = None) -> str:
    """Return only the masked string, without creating a restore map or items."""
    options = _structured_options(text, options)
    return _render_rules(text, options)


def redact_structured(
    text: str, options: RedactionOptions | None = None
) -> RedactionResult:
    """Mask supported patterns without a model. Names and free-form PII can remain."""
    options = _structured_options(text, options)
    return _redact_checked(text, options)


def _redact_checked(text: str, options: RedactionOptions) -> RedactionResult:
    items: list[RedactionItem] = []
    return RedactionResult(text, _render_rules(text, options, items), items)


def _render_rules(
    text: str, options: RedactionOptions, items: list[RedactionItem] | None = None
) -> str:
    hints, email_only = _scan(text, options)
    if email_only and not options.custom_terms:
        if "@" not in text:
            return text
        if "[" not in text:
            return _render_emails(text, options.consistent_placeholders, items)
    return render(text, _detect(text, options, hints, email_only), options, items)


def _render_emails(text: str, reuse: bool, items: list[RedactionItem] | None) -> str:
    """Disjoint regex matches need no candidate list, sorting or overlap merge."""
    seen: dict[str, str | RedactionItem] = {}
    number = 0

    def replace(match: re.Match[str]) -> str:
        nonlocal number
        original = match[0] if reuse or items is not None else ""
        previous = seen.get(original) if reuse else None
        if previous is None:
            number += 1
            token = f"[EMAIL_{number}]"
        elif isinstance(previous, str):
            return previous
        else:
            original, token = previous.original, previous.placeholder
        if items is not None:
            items.append(
                RedactionItem(
                    Label.EMAIL,
                    original,
                    token,
                    1.0,
                    match.start(),
                    match.end(),
                    "rule",
                )
            )
        if reuse and previous is None:
            seen[original] = items[-1] if items is not None else token
        return token

    return _EMAIL.sub(replace, text)
