"""Compare scanner and dictionary combinations in isolated processes."""

import argparse
import gc
import hashlib
import itertools
import json
import platform
import subprocess
import sys
from contextlib import ExitStack
from importlib.metadata import version
from pathlib import Path
from statistics import median
from time import perf_counter, process_time

HERE = Path(__file__).resolve().parent
WEIGHTS = {"elapsed_ms": 0.4, "cpu_ms": 0.3, "peak_mib": 0.3}


def workloads():
    from short_text import inputs

    terms = [f"Case {i:04}" for i in range(1000)]
    return {
        "Short messages": ([t for t, _ in inputs()[0]], []),
        "500-line log": (
            [
                "".join(
                    f"2026-08-01T12:03:45Z Ticket ID {i} client 192.0.2.1 member{i}@example.org completed\n"
                    for i in range(500)
                )
            ],
            [],
        ),
        "1,000 terms": (
            [f"Contact Case {i:04} for a refund for ticket #{i}." for i in range(100)],
            terms,
        ),
        "Dense overlaps": (
            ["🔒 " + " / ".join(terms * 3)],
            terms + ["Case 0", "Case 00", "Case 000"],
        ),
    }


def worker(scanner, matcher, cpu_index, zig):
    import psutil

    if cpu_index is not None:
        psutil.Process().cpu_affinity([cpu_index])
    texts, terms = json.loads(sys.stdin.buffer.readline())
    if scanner == "Python":
        sys.modules["re2"] = None
    if matcher == "Python":
        sys.modules["ahocorasick_rs"] = None
    from veilspan import RedactionOptions, _rules, redact_structured
    from veilspan._spans import Span
    from veilspan.models import Label

    if (_rules._prefilter is not None) != (scanner == "C++"):
        raise RuntimeError("Requested scanner is unavailable")
    options = RedactionOptions(custom_terms=tuple(terms))
    if terms and matcher == "C":
        import ahocorasick

        engine = ahocorasick.Automaton(ahocorasick.STORE_LENGTH)
        for term in options.custom_terms:
            engine.add_word(term)
        engine.make_automaton()
    if terms and matcher == "Rust":
        from ahocorasick_rs import AhoCorasick

        # This adapter is confined to the child process. It converts the
        # binding's exclusive ends to the inclusive ends of the C iterator.
        index = AhoCorasick(terms, store_patterns=False)

        class RustIndex:
            def iter(self, text):
                for _, start, end in index.find_matches_as_indexes(
                    text, overlapping=True
                ):
                    yield end - 1, end - start

        engine = RustIndex()
    if terms and matcher == "Zig":
        from zig_index import ZigIndex

        engine = ZigIndex(terms, zig)
    if terms and matcher != "Python":
        # Keep the original one-document benchmark interface independent
        # of the package's choice of default matcher and window size.
        def custom_spans(text, options):
            for last, length in engine.iter(text):
                yield Span(last + 1 - length, last + 1, Label.CUSTOM)

        _rules._custom_spans = custom_spans
    elif options._term_index is not None:
        raise RuntimeError("Unexpected term index")

    def run():
        for text in texts:
            redact_structured(text, options)

    run()
    print("ready", flush=True)
    for command in sys.stdin.buffer:
        if command.strip() != b"run":
            break
        gc.collect()
        started, cpu = perf_counter(), process_time()
        count = 0
        while process_time() - cpu < 0.32 or count < 3:
            run()
            count += 1
        elapsed, used = perf_counter() - started, process_time() - cpu
        if sys.platform == "win32":
            peak = psutil.Process().memory_info().peak_wset / 2**20
        else:
            import resource

            peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (
                2**20 if sys.platform == "darwin" else 1024
            )
        print(
            json.dumps(
                {
                    "elapsed_ms": elapsed * 1000 / count,
                    "cpu_ms": used * 1000 / count,
                    "peak_mib": peak,
                    "passes": count,
                }
            ),
            flush=True,
        )
    digest = hashlib.sha256()
    for text in texts:
        result = redact_structured(text, options)
        if result.restore(result.redacted_text) != text:
            raise RuntimeError("Restoration changed")
        digest.update(json.dumps(result.to_dict(), ensure_ascii=False).encode())
    print(digest.hexdigest(), flush=True)


def compare(cpu_index, zig):
    inputs = workloads()
    matchers = ["Python", "C", "Rust"]
    if zig:
        matchers.append("Zig")
    modes = list(itertools.product(("Python", "C++"), matchers))
    rounds = len(modes)
    runs = {f"{s} + {m}": {name: [] for name in inputs} for s, m in modes}
    flags = ["--cpu", str(cpu_index)] if cpu_index is not None else []
    if zig:
        flags.extend(["--zig", zig])
    for name, payload in inputs.items():
        # Use one fresh process per combination per workload. Wait for every
        # warm-up to finish, then run exactly one timed trial at a time.
        with ExitStack() as stack:
            workers = {}
            for scanner, matcher in modes:
                child = stack.enter_context(
                    subprocess.Popen(
                        [
                            sys.executable,
                            str(Path(__file__).resolve()),
                            *flags,
                            "--worker",
                            scanner,
                            matcher,
                        ],
                        stdin=subprocess.PIPE,
                        stdout=subprocess.PIPE,
                    )
                )
                workers[f"{scanner} + {matcher}"] = child
                child.stdin.write(json.dumps(payload).encode() + b"\n")
                child.stdin.flush()
                if child.stdout.readline().strip() != b"ready":
                    raise RuntimeError("Worker could not start")
            for round_id in range(rounds):
                # Each worker occupies each position once. Adjacent pairs
                # are balanced across rounds as well (Williams design).
                for i in range(rounds):
                    position = (i + 1) // 2 if i % 2 else -(i // 2)
                    scanner, matcher = modes[(round_id + position) % rounds]
                    mode = f"{scanner} + {matcher}"
                    child = workers[mode]
                    child.stdin.write(b"run\n")
                    child.stdin.flush()
                    runs[mode][name].append(json.loads(child.stdout.readline()))
            checksums = set()
            for child in workers.values():
                child.stdin.close()
                checksums.add(child.stdout.readline().strip())
                if child.wait() != 0:
                    raise RuntimeError("Worker failed")
            if len(checksums) != 1 or b"" in checksums:
                raise RuntimeError(f"Output changed for {name}")
            print(
                f"{name}: {rounds * rounds} trials verified",
                file=sys.stderr,
                flush=True,
            )
    results = {}
    for mode, samples in runs.items():
        results[mode] = {
            name: {key: median(sample[key] for sample in trials) for key in WEIGHTS}
            for name, trials in samples.items()
        }
    for name in inputs:
        best = {
            key: min(rows[name][key] for rows in results.values()) for key in WEIGHTS
        }
        for rows in results.values():
            row = rows[name]
            row["score"] = 100 * sum(
                weight * best[key] / row[key] for key, weight in WEIGHTS.items()
            )
    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "cpu_index": cpu_index,
        "packages": {
            name: version(name)
            for name in (
                "veilspan",
                "google-re2",
                "pyahocorasick",
                "ahocorasick-rs",
                "psutil",
            )
        },
        "weights": WEIGHTS,
        "rounds": rounds,
        "outputs_equal": True,
        "scores": {
            mode: sum(v["score"] for v in rows.values()) / len(rows)
            for mode, rows in results.items()
        },
        "medians": results,
        "samples": runs,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cpu",
        type=int,
        help="Pin each child to this logical CPU on Windows or Linux.",
    )
    parser.add_argument(
        "--zig", help="Path to the locally compiled zig_terms shared library."
    )
    parser.add_argument("--worker", nargs=2, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        worker(*args.worker, args.cpu, args.zig)
    else:
        print(json.dumps(compare(args.cpu, args.zig), indent=2))
