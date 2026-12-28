"""English ages with explicit context, in original character coordinates."""

from __future__ import annotations

import re
from collections.abc import Iterator

from ._patterns import compile_rule

_DASH = r"\-‐‑‒–—"
_ONE = r"(?:one|two|three|four|five|six|seven|eight|nine)"
_TEEN = r"(?:ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen)"
_TENS = r"(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)"
_JOIN = rf"[ \t{_DASH}]"
_SMALL = rf"(?:{_TENS}(?:{_JOIN}{_ONE})?|{_TEEN}|{_ONE})"
_OVER_100 = rf"one{_JOIN}hundred(?:{_JOIN}(?:and{_JOIN})?(?:twenty(?:{_JOIN}(?:one|two|three|four|five))?|{_TEEN}|{_ONE}))?"
_NUMBER = (
    rf"(?:\d{{1,3}}(?:\.\d|[¼½¾])?|{_OVER_100}|{_SMALL}|zero)"
    rf"(?:{_JOIN}and{_JOIN}a{_JOIN}half)?"
)
_RANGE = rf"(?:[ \t]{{0,3}}[{_DASH}][ \t]{{0,3}}|[ \t]+(?:to|and|through)[ \t]+)"


def _value(number: str) -> str:
    return rf"(?P<value>(?P<first>{number})(?:{_RANGE}(?P<last>{number}))?\+?)"


_VALUE = _value(_NUMBER)
# A mean may be reported to two decimal places. Retain the stricter grammar
# for an individual's age so version strings and amounts stay out.
_STAT_VALUE = _value(rf"(?:\d{{1,3}}\.\d{{2}}|{_NUMBER})")
_END = rf"(?!\w|[.,/:{_DASH}]\d|%|\.\.)"
_UNIT = r"(?:years?|yrs?|months?|mos?|weeks?|wks?|days?|hours?)"
_PART = r"(?:,?[ \t]+(?:and[ \t]+)?(?P<part>\d{1,2})[ \t]+(?:months?|weeks?|days?)\b)"
_AGE_KEY = (
    r"(?:age[ds]?|(?:patient|child|applicant|member|user)[ _-]?age)"
    r"(?:[ _-]?(?:in[ _-]?)?(?:years?|months?|days?)|[ \t]*\((?:years?|yrs?\.?|months?|days?)\)"
    r"|/(?:sex|gender)|[ _-](?:group|range|bracket)|[ \t]+at[ \t]+(?:diagnosis|admission|onset|death))?"
)
_STAT_KEY = rf"(?:average|median|mean|avg\.?)[ _-]+{_AGE_KEY}"
_SEPARATOR = (
    r"(?:[ \t]+of[ \t]+(?:(?:the|our|these)[ \t]+)?"
    r"(?:patients?|users?|child|children|applicants?|subjects?|clients?|participants?|"
    r"respondents?|members?|employees?|students?))?"
    r"""["'*]{0,3}[ \t]{0,64}(?:[:=|,?][ \t*]{0,64}|(?:is|was|of|as|[-–—])[ \t]+)?"""
    r"(?:which (?:is|was) |such as )?"
    # Don't take the number of the next survey question as the answer.
    r"""(?:\r?\n[ \t]{0,8}(?:[-*][ \t]+)?(?!\d{1,3}[.)][ \t]))?"""
    r"""(?:answer[ \t]*[:=][ \t]*)?["']?"""
    r"(?:(?:about|around|approximately|between|nearly|over|under)[ \t]+)?"
)


def _field(key: str, value: str) -> str:
    return (
        rf"\b(?<!-){key}(?!\w){_SEPARATOR}{value}(?:{_END}|(?=(?:yo|{_UNIT}|[mf])\b))"
        rf"(?:[ \t]+{_UNIT}{_PART})?"
    )


_FIELD = _field(rf"(?:{_AGE_KEY}|how old are you)", _VALUE)
_STAT_FIELD = _field(_STAT_KEY, _STAT_VALUE)
_LIST_ITEM = rf"(?:,[ \t]{{0,8}}(?:and[ \t]+)?|[ \t]+and[ \t]+)({_NUMBER}){_END}"
_OLD = (
    rf"(?<![\w./{_DASH}]){_VALUE}\*{{0,2}}"
    rf"(?:{_JOIN}?(?:y/?o|y\.o\.?)\b|{_JOIN}?{_UNIT}"
    rf"{_PART}?"
    rf"{_JOIN}(?:olds?|young|of age)\b|(?:st|nd|rd|th)[ \t]+birthday\b|"
    rf"{_JOIN}(?P<band>age{_JOIN}(?:group|bracket|range))\b)"
)
_PERSON_LEAD = (
    r"(?:i(?: am| was|['’]m)|(?:he|she|who)(?: is| was|['’]s)|"
    r"(?:you|they|who)(?: are|['’]re)|(?:i|he|she|they|you)(?:['’](?:ve|d|s)| (?:had|has|have))? "
    r"(?:just )?(?:turned|turns?|turning)|(?:my|our) (?:son|daughter|child|baby) is)"
    r"[ \t]+(?:now |almost |only |just |turning )?"
)
_DECADE_LEAD = (
    rf"(?:his|her|their|my|our|age:?) (?:early{_JOIN}|mid{_JOIN}|late{_JOIN})?"
)
_DECADE = r"[1-9]0['’]?s|teens|twenties|thirties|forties|fifties|sixties|seventies|eighties|nineties"
_PERSON = (
    rf"\b(?:{_PERSON_LEAD}(?P<age>{_NUMBER})"
    r"(?=[ \t]*(?:[.,!?;](?!\d)|$|\n|(?:and|when|today|tomorrow|yesterday|now|last|next)\b))|"
    rf"{_DECADE_LEAD}(?P<decade>{_DECADE})\b)"
)
_CLINICAL = re.compile(
    r"(?<![\w./-])(?P<age>\d{1,3})[ \t]?/?[ \t]?(?:[mf]\b|(?:male|female)\b)",
    re.IGNORECASE,
)
_PATIENT = re.compile(
    r"\b(?:patient|pt\.?|child|infant|baby|subject)(?:[ \t]+is)?(?:[ \t]+an?)?[ \t:=,(-]*$",
    re.IGNORECASE,
)
_DESCRIPTOR = re.compile(
    r"\b(?:an?[ \t]+(\d{1,3})[ \t]+\*{0,2}(?:male|female|man|woman|aged?)\b\*{0,2}"
    r"|(?:man|woman|male|female|boy|girl|child|infant|patient|person) of (\d{1,3}) "
    r"(?:years?|months?)\b(?! +(?:of|experience|service|employment)\b))",
    re.IGNORECASE,
)
# Ordinary shelf life, cache ages and asset ages are not personal details.
_OBJECT = (
    r"(?:cache|cookie|domain|file|record|data|document|server|device|system|"
    r"account|password|car|vehicle|building|house|tree|wine|whisk(?:e)?y|"
    r"cheese|cheddar|equipment|software|service|company|project|business|contract|dog|cat|horse)"
)
_BEFORE = re.compile(
    rf"\b(?:max|min|minimum|maximum|average|median|mean|{_OBJECT}(?: entry)?)"
    r"(?:['’]s)?(?:[ \t]+(?:is|was))?[ \t,:=_-]+$",
    re.IGNORECASE,
)
_AFTER = re.compile(
    rf"[ \t]+(?:(?:legacy|billing|old|red|white)[ \t]+){{0,2}}{_OBJECT}\b"
    r"|[ \t]*(?:(?:seconds?|secs?|minutes?|mins?|milliseconds?|ms|bytes?|percent)\b|%)",
    re.IGNORECASE,
)
_YEAR_ABBR = re.compile(r"yo\b")
_AGE_WORD = re.compile("age")
_DESCRIPTOR_CUE = re.compile(r"an?[ \t]+\d| of \d")
_OLD_HINTS = ("old", "young", "birthday", "y/o", "y.o", "of age")
_PERSON_HINTS = (
    "i am",
    "i was",
    "i'm",
    "i’m",
    "he is",
    "he was",
    "he's",
    "he’s",
    "who",
    "you are",
    "'re",
    "’re",
    "they are",
    " turn",
    "son is",
    "daughter is",
    "child is",
    "baby is",
    "0s",
    "0's",
    "0’s",
    "twenties",
    "thirties",
    "forties",
    "fifties",
    "sixties",
    "seventies",
    "eighties",
    "nineties",
    "teens",
)
_CLINICAL_HINT = re.compile(r"\d[ \t]?/?[ \t]?(?:[mf]\b|male|female|man|woman)")
_AGE_UNITS = re.compile(
    rf"{_JOIN}?(?:(?:y/?o|y\.o\.?)|{_UNIT}(?:{_JOIN}(?:olds?|young|of age))?)",
    re.IGNORECASE,
)


def age_units_only(text: str, start: int, end: int) -> bool:
    """A temporal analyzer may include ' years old' in a detected age."""
    return start == end or (
        start < end and _AGE_UNITS.fullmatch(text, start, end) is not None
    )


_DIGITS = re.compile(r"\d+")
_SHORT_UNIT = re.compile(
    r"[ \t-]*(?:months?|mos?|weeks?|wks?|days?|hours?)\b", re.IGNORECASE
)


def _valid(value: str) -> bool:
    whole = _DIGITS.match(value)
    return not whole or int(whole[0]) <= 125


_AFTER_NAME = re.compile(
    r",[ \t]{1,8}(\d{1,3})(?=\.?[ \t]*(?:\r?\n|$)|"
    r",[ \t]+(?:who|a|an|has|had|is|was|works|lives|from|reported|presented)\b)",
    re.IGNORECASE,
)
_OTHER_COLUMN = re.compile(
    r"\b(?:name|participant|student|customer|employee)[ \t]*,[ \t]*"
    r"(?:score|count|quantity|qty|amount|cost|price|points?|rank|hours?|id)\b",
    re.IGNORECASE,
)


def age_after_name(text: str, end: int) -> tuple[int, int] | None:
    """Use an established personal name to disambiguate a comma-delimited age."""
    m = _AFTER_NAME.match(text, end)
    if not m or not _valid(m[1]):
        return None
    # In a short CSV roster the number might belong to a different column.
    for row in reversed(text[max(0, end - 512) : end].splitlines()[:-1]):
        if "," not in row:
            break
        if _OTHER_COLUMN.search(row):
            return None
    return m.span(1)


_COLUMN = rf"""[\s*"'_]*(?:{_AGE_KEY}|(?P<stat>{_STAT_KEY}))[\s*"'_]*"""
_CELL = rf"""[\s*"'_]*{_VALUE}[\s*"'_]*"""
_STAT_CELL = rf"""[\s*"'_]*{_STAT_VALUE}[\s*"'_]*"""
_CSV_PART = re.compile(r'"(?:[^"\r\n]|"")*"|,')


def _cells(line: str, sep: str) -> list[str]:
    if sep != "," or '"' not in line:
        return line.split(sep)
    # Retain quotes and spaces: a CSV decoder loses original character offsets.
    out = []
    start = 0
    for m in _CSV_PART.finditer(line):
        if m[0] == ",":
            out.append(line[start : m.start()])
            start = m.end()
    out.append(line[start:])
    return out


def _table_ages(text: str, include_age_statistics: bool) -> Iterator[tuple[int, int]]:
    """Read labeled age columns only within a contiguous, aligned table."""
    sep = None
    width = 0
    columns: dict[int, re.Pattern[str]] = {}
    offset = 0
    after_header = False
    for line in text.splitlines(keepends=True):
        if after_header and not line.strip():
            # A single spacer after the header is common in exported forms.
            # A blank line after data still ends the table.
            after_header = False
        elif sep is None or len(cells := _cells(line, sep)) != width:
            after_header = False
            sep = next((s for s in ("|", "\t", ",") if s in line), None)
            if sep is not None:
                header = _cells(line, sep)
                columns.clear()
                for i, name in enumerate(header):
                    key = compile_rule(_COLUMN).fullmatch(name)
                    if key and (include_age_statistics or not key["stat"]):
                        columns[i] = compile_rule(_STAT_CELL if key["stat"] else _CELL)
                if not columns:
                    sep = None
                else:
                    width = len(header)
                    after_header = True
        else:
            after_header = False
            start = offset
            for i, cell in enumerate(cells):
                if i in columns:
                    m = columns[i].fullmatch(cell)
                    if (
                        m
                        and _valid(m["first"])
                        and (not m["last"] or _valid(m["last"]))
                    ):
                        yield start + m.start("value"), start + m.end("value")
                start += len(cell) + 1
        offset += len(line)


def age_spans(
    text: str,
    *,
    healthcare: bool,
    lower: str | None = None,
    include_age_statistics: bool = False,
    check_person: bool = True,
) -> Iterator[tuple[int, int]]:
    """Match age values, leaving units, labels and surrounding prose intact."""
    if lower is None:
        lower = text.lower()
    # Avoid parsing every occurrence of "page", "message" and "storage".
    has_field = "age" in lower and any(
        not m.start()
        or not lower[m.start() - 1].isalnum()
        or lower.endswith(
            ("patient", "child", "applicant", "member", "user"), 0, m.start()
        )
        for m in _AGE_WORD.finditer(lower)
    )
    # Remember the value's position so a second cue such as "years old"
    # cannot turn an excluded group statistic into a personal age.
    statistics: set[int] = set()
    for pattern, enabled in (
        (
            _STAT_FIELD,
            has_field
            and any(word in lower for word in ("average", "mean", "median", "avg")),
        ),
        (_FIELD, has_field or "how old are you" in lower),
        (
            _OLD,
            (has_field and ("group" in lower or "bracket" in lower or "range" in lower))
            or any(cue in lower for cue in _OLD_HINTS)
            or _YEAR_ABBR.search(lower),
        ),
    ):
        if not enabled:
            continue
        for m in compile_rule(pattern).finditer(text):
            if pattern is _STAT_FIELD:
                statistics.add(m.start("value"))
                if not include_age_statistics:
                    continue
            elif m.start("value") in statistics:
                continue
            if pattern is _OLD and m["band"] and not m["first"][0].isdecimal():
                # "One age group" counts groups rather than giving an age.
                continue
            if (
                not _valid(m["first"]) or (m["last"] and not _valid(m["last"]))
            ) and not (
                _SHORT_UNIT.match(text, m.end("value"))
                or re.search(
                    r"(?:months?|days?)",
                    text[m.start() : m.start("value")],
                    re.IGNORECASE,
                )
            ):
                continue
            if _BEFORE.search(text[max(0, m.start() - 40) : m.start()]):
                continue
            if _AFTER.match(text, m.end()):
                continue
            if (
                m["last"]
                and text[m.end("first") : m.start("last")].strip().lower() == "and"
                and pattern is not _OLD
                and not (m[0].lower().startswith("ages") or "between" in m[0].lower())
            ):
                yield m.span("first")
            elif m["part"]:
                yield m.start("value"), m.end("part")
            else:
                yield m.span("value")
            if pattern is _FIELD and m[0].lower().startswith("ages"):
                end = m.end()
                while (item := compile_rule(_LIST_ITEM).match(text, end)) and _valid(
                    item[1]
                ):
                    yield item.span(1)
                    end = item.end()
    if check_person and any(cue in lower for cue in _PERSON_HINTS):
        for m in compile_rule(_PERSON).finditer(text):
            if m["decade"]:
                yield m.span("decade")
            elif _valid(m["age"]):
                yield m.span("age")
    clinical = ("m" in lower or "f" in lower) and _CLINICAL_HINT.search(lower)
    if (
        has_field
        or clinical
        or (" of " in lower and ("year" in lower or "month" in lower))
    ) and _DESCRIPTOR_CUE.search(lower):
        for m in _DESCRIPTOR.finditer(text):
            if (
                m.lastindex
                and _valid(m[m.lastindex])
                and not _AFTER.match(text, m.end())
            ):
                yield m.span(m.lastindex)
    if clinical:
        for m in _CLINICAL.finditer(text):
            prefix = text[max(0, m.start() - 32) : m.start()]
            if _valid(m["age"]) and (
                _PATIENT.search(prefix)
                or (
                    healthcare
                    and (
                        not prefix.strip()
                        or prefix.rstrip(" \t").endswith(("\n", ":", "("))
                    )
                )
            ):
                yield m.span("age")
    if has_field and "\n" in text and any(sep in text for sep in ("|", "\t", ",")):
        yield from _table_ages(text, include_age_statistics)
