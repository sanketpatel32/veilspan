"""Measure Python allocations for 10,000 generated records without a model."""

import gc
import tracemalloc

from veilspan import Label, Redact, RedactionOptions, redact_structured, redact_text

RECORDS = 10_000


def measure(redact):
    gc.collect()
    tracemalloc.start()
    try:
        texts = (f"Contact person{i}@example.org if needed." for i in range(RECORDS))
        count = 0
        for result in redact(texts):
            if result.redacted_text != "Contact [EMAIL_1] if needed.":
                raise ValueError("Unexpected masked text")
            if (
                result.restore(result.redacted_text)
                != f"Contact person{count}@example.org if needed."
            ):
                raise ValueError("Restoration or record order changed")
            count += 1
        if count != RECORDS:
            raise ValueError("Record count changed")
        return tracemalloc.get_traced_memory()[1] / 2**20
    finally:
        tracemalloc.stop()


if __name__ == "__main__":
    options = RedactionOptions(labels=frozenset({Label.EMAIL}))
    with Redact(backend="python", default_options=options) as client:
        client.redaction("test@example.org")
        for method in (client.redact_many, client.iter_redact):
            print(
                f"{method.__name__} peak Python allocations {measure(method):.3f} MiB"
            )

    document = "".join(f"write to person{i}@example.org\n" for i in range(RECORDS))
    for method in (redact_structured, redact_text):
        gc.collect()
        tracemalloc.start()
        result = method(document)
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        masked = result if isinstance(result, str) else result.redacted_text
        if masked.count("[EMAIL_") != RECORDS or "@" in masked:
            raise ValueError("Unexpected document output")
        print(f"{method.__name__} peak Python allocations {peak / 2**20:.3f} MiB")
        del result, masked
