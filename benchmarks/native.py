"""Measure warm local redaction and report which native libraries are active."""

from statistics import median
from time import perf_counter

from veilspan import RedactionOptions, _rules, redact_structured, redact_text


def measure(name, texts, options=None):
    for text in texts:
        result = redact_structured(text, options)
        if not result or result.restore(result.redacted_text) != text:
            raise ValueError("Detection or restoration failed")
        if redact_text(text, options) != result.redacted_text:
            raise ValueError("Text-only and reversible outputs differ")
    timings = {redact_structured: [], redact_text: []}
    for trial in range(12):
        for method in reversed(timings) if trial % 2 else timings:
            start = perf_counter()
            for text in texts:
                method(text, options)
            timings[method].append(perf_counter() - start)
    for method, durations in timings.items():
        print(
            f"{name} ({len(texts)} documents) {method.__name__} {median(durations) * 1000:.3f} ms"
        )


if __name__ == "__main__":
    options = RedactionOptions(
        custom_terms=tuple(f"Case {i:04}" for i in range(999)) + ("Project Maple",)
    )
    print(f"RE2 enabled {_rules._prefilter is not None}")
    print(f"Term index enabled {options._term_index is not None}")
    messages = [f"Email {i}@example.org for help." for i in range(500)]
    log = "".join(
        f"2026-08-01T12:03:45Z Ticket ID {i} client 192.0.2.1 member{i}@example.org completed\n"
        for i in range(500)
    )
    tickets = [
        f"Contact Project Maple for a refund for ticket #{i}." for i in range(100)
    ]
    measure("Email messages", messages)
    measure("500-line log", [log])
    measure("1,000 custom terms", tickets, options)
