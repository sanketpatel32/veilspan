"""Exercise isolated restore maps on mixed, synthetic requests with bounded input."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter

from veilspan import Redact, RedactionOptions


def record(i):
    if i % 4 == 0:
        return (
            f"Dear Ana Lee, email person{i}@example.org",
            "Dear [PERSON_1], email [EMAIL_1]",
        )
    if i % 4 == 1:
        return (
            f"🚲 acct_{i:08}_12 from 192.0.2.10",
            "🚲 [CUSTOMER_ID_1] from [IP_ADDRESS_1]",
        )
    if i % 4 == 2:
        return f"API_KEY=demo_{i} Case {i % 100:04}", "API_KEY=[API_KEY_1] [CUSTOM_1]"
    return f"View https://example.org/users/{i}", "View [URL_1]"


def exercise(indices, options, batch_size):
    with Redact(backend="python", default_options=options) as client:
        records = (record(i)[0] for i in indices)
        results = client.iter_redact(records, batch_size=batch_size)
        for i, result in zip(indices, results, strict=True):
            text, expected = record(i)
            if result.redacted_text != expected or result.restore(expected) != text:
                raise RuntimeError(f"Incorrect mask or restore mapping at record {i}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--records", type=int, default=100_000)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--batch-size", type=int, default=100)
    args = parser.parse_args()
    if (
        min(args.workers, args.batch_size, args.records) < 1
        or args.workers > args.records
    ):
        parser.error("Use positive values and at least one record per worker.")
    options = RedactionOptions(
        custom_terms=tuple(f"Case {i:04}" for i in range(100)), max_chars=8192
    )
    start = perf_counter()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        jobs = [
            pool.submit(
                exercise,
                range(
                    i * args.records // args.workers,
                    (i + 1) * args.records // args.workers,
                ),
                options,
                args.batch_size,
            )
            for i in range(args.workers)
        ]
        for job in jobs:
            job.result()
    elapsed = perf_counter() - start
    print(
        f"Verified {args.records:,} records in {elapsed:.2f} s ({args.records / elapsed:,.0f} records/s)"
    )
