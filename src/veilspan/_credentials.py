"""Mask explicit credential fields and recognizable credential formats."""

from __future__ import annotations

import re
from collections.abc import Iterator

from ._patterns import field_matches
from ._spans import Span
from .models import _TOKEN, Label

_FIELD_CUES = ("password", "passwd", "passphrase", "pwd", "key", "token", "secret")
_PREFIX_CUES = (
    "sk-",
    "sk_",
    "ghp_",
    "gho_",
    "ghr_",
    "ghs_",
    "ghu_",
    "github_pat_",
    "xox",
    "AIza",
    "AKIA",
)
_FIELD = re.compile(
    r"(?:\b|_)(?:(?P<password>password|passwd|pwd|passphrase)|"
    r"(?P<key>api[ _-]?key|secret[ _-]?key|client[ _-]?secret|access[ _-]?key)|"
    r"(?P<token>(?:(?:bearer|auth|access|refresh|session|api|id)[ _-]?)?token))"
    r"""\b["'*]{0,3}[ \t]{0,12}(?:(?:value|provided|used)[ \t]{0,6})?"""
    r"""(?:[:=|][ \t*]{0,8}|(?:is|-)[ \t]+)""",
    re.IGNORECASE,
)
_LABELS = {"password": Label.PASSWORD, "key": Label.API_KEY, "token": Label.AUTH_TOKEN}
_ENV_REFERENCE = re.compile(r"\$\{?[A-Z_][A-Z_0-9]*\}?")
_BARE = re.compile(r"""[^\s"'\x60,;|<>{}]+""")
_QUERY_VALUE = re.compile(r"""[^\s"'\x60,;|<>{}&#]+""")
_QUOTED = {
    quote: re.compile(rf"""(?:\\[^\r\n]|[^{quote}\\\r\n])+""") for quote in "\"'\x60"
}
_PLACEHOLDER = re.compile(
    r"(?:null|none|unknown|true|false|undefined|redacted|hidden|masked|not|missing|"
    r"unavailable|invalid|required|expired|empty|optional|incorrect|disabled|unset|"
    r"n/?a|x{3,}|[*•]+|\[redacted\]|your[_-].*(?:here|key|token|password))",
    re.IGNORECASE,
)
_AUTH = re.compile(
    r"\b(?:(authorization)[ \t]*:[ \t]*)?(?:bearer|basic)[ \t]+"
    r"([A-Za-z0-9._~+/-]{8,}={0,2})(?![\w-])",
    re.IGNORECASE,
)
_COOKIE_HEADER = re.compile(
    r"^[ \t]*(set-)?cookie[ \t]*:[ \t]*([^\r\n]*)", re.IGNORECASE | re.MULTILINE
)
_SESSION_COOKIE = re.compile(
    r"(?:^|;)[ \t]*(?:__(?:host|secure)-)?"
    r"(?:sid|session(?:[._-]?(?:id|token))?|jsessionid|phpsessid|asp\.net_sessionid|"
    r"connect\.sid|auth|jwt|(?:csrf|xsrf|access|refresh|auth)[._-]?token)"
    r"""[ \t]*=[ \t]*(?:"([^";]+)"|([^;" \t]+))""",
    re.IGNORECASE,
)
_PREFIXED = re.compile(
    r"(?<![\w-])(?:(?P<key>sk-(?:proj-)?|sk_(?:live|test)_|AIza|AKIA)|"
    r"(?:gh[oprsu]_|github_pat_|xox[baprs]-))[A-Za-z0-9_-]{16,}(?![\w-])"
)
_PEM = re.compile(r"-----(BEGIN|END) ((?:[A-Z0-9]+ )?PRIVATE KEY)-----")
_DATABASE = re.compile(
    r"\b(?:postgres(?:ql)?|mysql|mariadb|mongodb|rediss?|mssql|amqps?)(?:\+[\w-]+)?"
    r"""://([^\s/"'\x60<>@]+)@[^\s"'\x60<>]+""",
    re.IGNORECASE,
)


def _fields(text: str, labels: frozenset[Label], lower: str) -> Iterator[Span]:
    for match in field_matches(_FIELD, text, lower):
        group = match.lastgroup
        assert group
        label = _LABELS[group]
        start = match.end()
        if label not in labels or start == len(text):
            continue
        quote = _QUOTED.get(text[start])
        if quote:
            start += 1
        # A leading underscore belongs to a longer configuration key.
        key = match.start()
        query = key > 0 and text[key - 1] in "?&" and text[key] != "_"
        value = (quote or (_QUERY_VALUE if query else _BARE)).match(text, start)
        if not value:
            continue
        raw = value[0] if quote else value[0].rstrip(".,;)")
        if (
            not raw
            or raw.startswith(("os.getenv(", "os.environ[", "process.env."))
            or text.startswith("${", start)
            or (raw[0] == "$" and _ENV_REFERENCE.fullmatch(raw))
            or (raw[0] == "[" and _TOKEN.fullmatch(raw))
            or _PLACEHOLDER.fullmatch(raw)
            or (label == Label.AUTH_TOKEN and len(raw) < 6)
        ):
            continue
        yield Span(start, start + len(raw), label)


def credential_spans(
    text: str,
    lower: str,
    labels: frozenset[Label],
    *,
    hints: set[str] | frozenset[str] | None = None,
) -> Iterator[Span]:
    fields = (
        "credential_field" in hints
        if hints is not None
        else any(cue in lower for cue in _FIELD_CUES)
    )
    if fields:
        yield from _fields(text, labels, lower)
    if Label.AUTH_TOKEN in labels and ("bearer" in lower or "basic" in lower):
        for m in _AUTH.finditer(text):
            value = m[2].rstrip(".")
            if (
                value
                and (m[1] or not value.isalpha())
                and not _PLACEHOLDER.fullmatch(value)
            ):
                yield Span(m.start(2), m.start(2) + len(value), Label.AUTH_TOKEN)
    if Label.AUTH_TOKEN in labels and "cookie" in lower:
        for header in _COOKIE_HEADER.finditer(text):
            # Set-Cookie has only one value. Its remaining pairs are attributes.
            body = header[2].partition(";")[0] if header[1] else header[2]
            for pair in _SESSION_COOKIE.finditer(body):
                group = 1 if pair[1] else 2
                if _TOKEN.fullmatch(pair[group]) or _PLACEHOLDER.fullmatch(pair[group]):
                    continue
                start, end = pair.span(group)
                yield Span(
                    header.start(2) + start, header.start(2) + end, Label.AUTH_TOKEN
                )
    prefixed = (
        "credential_prefix" in hints
        if hints is not None
        else any(cue in text for cue in _PREFIX_CUES)
    )
    if prefixed:
        for m in _PREFIXED.finditer(text):
            label = Label.API_KEY if m["key"] else Label.AUTH_TOKEN
            if label in labels:
                yield Span(*m.span(), label)
    if Label.DATABASE_URI in labels and "://" in text and "@" in text:
        for m in _DATABASE.finditer(text):
            if ":" in m[1]:
                yield Span(
                    m.start(),
                    m.start() + len(m[0].rstrip(".,;)]}")),
                    Label.DATABASE_URI,
                )
    if Label.PRIVATE_KEY in labels and "PRIVATE KEY-----" in text:
        # A single pass over markers avoids repeatedly rescanning truncated keys.
        opening = None
        for marker in _PEM.finditer(text):
            if marker[1] == "BEGIN":
                opening = marker
            elif opening and opening[2] == marker[2]:
                yield Span(opening.start(), marker.end(), Label.PRIVATE_KEY)
                opening = None
