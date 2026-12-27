"""Compare loop responsiveness and resource usage on the same synthetic records."""

import argparse
import asyncio
import json
import platform
import subprocess
import sys
from statistics import median
from time import perf_counter, process_time

import psutil
from load import record

from veilspan import AsyncRedact, Redact, RedactionOptions, __version__

MODES = {"inline": 100, "async_1": 1, "async_32": 32, "async_100": 100}
OPTIONS = RedactionOptions(
    custom_terms=tuple(f"Case {i:04}" for i in range(100)), max_chars=8192
)


def verify(i, result):
    text, expected = record(i)
    if result.redacted_text != expected or result.restore(expected) != text:
        raise RuntimeError(f"Mask, order or restore failed at index {i}")


async def exercise(client, mode, count):
    texts = (record(i)[0] for i in range(count))
    results = client.iter_redact(texts, batch_size=MODES[mode])
    seen = 0
    if mode == "inline":
        for result in results:
            verify(seen, result)
            seen += 1
    else:
        async for result in results:
            verify(seen, result)
            seen += 1
    if seen != count:
        raise RuntimeError("Incorrect result count")


async def trial(client, mode, count):
    loop = asyncio.get_running_loop()
    longest = 0.0
    ticks = 0

    def pulse():
        nonlocal last, longest, ticks, timer
        now = perf_counter()
        longest = max(longest, now - last)
        last = now
        ticks += 1
        timer = loop.call_later(0.002, pulse)

    start = last = perf_counter()
    cpu = process_time()
    timer = loop.call_later(0.002, pulse)
    try:
        await exercise(client, mode, count)
    finally:
        timer.cancel()
    end = perf_counter()
    # Include both edges of the measurement, even if no timer was serviced.
    return {
        "records_s": round(count / (end - start), 1),
        "cpu_ms": round(1000 * (process_time() - cpu), 3),
        "longest_gap_ms": round(1000 * max(longest, end - last), 3),
        "timer_callbacks": ticks,
    }


async def measure(mode, count, rounds):
    async def run(client):
        await exercise(client, mode, min(count, 200))
        return [await trial(client, mode, count) for _ in range(rounds)]

    if mode == "inline":
        with Redact(backend="python", default_options=OPTIONS) as client:
            samples = await run(client)
    else:
        async with AsyncRedact(backend="python", default_options=OPTIONS) as client:
            samples = await run(client)
    mem = psutil.Process().memory_info()
    ram = "peak_wset" if hasattr(mem, "peak_wset") else "rss"
    return {
        "batch_size": MODES[mode],
        f"{ram}_mib": round(getattr(mem, ram) / 2**20, 2),
        "medians": {key: median(s[key] for s in samples) for key in samples[0]},
        "trials": samples,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--records", type=int, default=5000)
    parser.add_argument("--rounds", type=int, default=5)
    parser.add_argument("--worker", choices=MODES, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if min(args.records, args.rounds) < 1:
        parser.error("Counts must be positive")
    if args.worker:
        print(json.dumps(asyncio.run(measure(args.worker, args.records, args.rounds))))
        return
    report = {
        "version": __version__,
        "python": platform.python_version(),
        "platform": platform.system(),
        "records": args.records,
        "rounds": args.rounds,
        "timer_ms": 2,
        "results": {},
    }
    for mode in MODES:
        cmd = [sys.executable, __file__, *sys.argv[1:], "--worker", mode]
        report["results"][mode] = json.loads(subprocess.check_output(cmd))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
