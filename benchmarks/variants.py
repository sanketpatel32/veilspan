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


def package_workloads():
    """Mix the original engine inputs with application-level workloads."""
    from expanded import panels

    examples = {
        name: (texts, terms, "general", "mask")
        for name, (texts, terms) in workloads().items()
    }
    examples["Six panels"] = (
        [t for _, _, groups in panels() for t, _ in groups["expanded"][::21]],
        [],
        "general",
        "mask",
    )
    for name, template, profile in (
        (
            "Plain messages",
            "Message {} successfully processed with automatic retry.",
            "general",
        ),
        ("Unicode", "🔒 Email person{}@example.org, age 39.", "general"),
        (
            "Credentials",
            "API_KEY=demo-value-{} password=exampleABC123 bearer sample123456",
            "general",
        ),
        (
            "Healthcare",
            "Patient ID: X-50{}, MRN: A-80001. Age: 37. 1992-09-22.",
            "healthcare",
        ),
        (
            "Finance",
            "Payment ref: AB-4000{} card 4111 1111 1111 1111, at 03:40",
            "finance",
        ),
    ):
        examples[name] = ([template.format(i) for i in range(300)], [], profile, "mask")
    emails = ["".join(f"Write to person{i}@example.org\n" for i in range(2000))]
    examples["Email list"] = (emails, [], "general", "mask")
    examples["Email list, text only"] = (emails, [], "general", "text")
    examples["Restore and summarize"] = (
        [f"Email member{i}@example.org." for i in range(300)],
        [],
        "general",
        "restore",
    )
    return examples


def worker(scanner, matcher, cpu_index, zig):
    import psutil

    if cpu_index is not None:
        psutil.Process().cpu_affinity([cpu_index])
    payload = json.loads(sys.stdin.buffer.readline())
    texts, terms = payload[:2]
    profile, action = payload[2:] or ("general", "mask")
    wheel = scanner in {"native-wheel", "portable-wheel"}
    if wheel:
        sys.path.insert(0, matcher)
    if scanner in {"Python", "portable-wheel"}:
        sys.modules["re2"] = None
    if matcher == "Python" or scanner == "portable-wheel":
        sys.modules["ahocorasick_rs"] = None
    from veilspan import RedactionOptions, _rules, redact_structured
    from veilspan._spans import Span
    from veilspan.models import Label

    if wheel and Path(_rules.__file__).parents[1] != Path(matcher):
        raise RuntimeError("Expected to import the selected wheel")
    if (_rules._prefilter is not None) != (scanner in {"C++", "native-wheel"}):
        raise RuntimeError("Requested scanner is unavailable")
    options = RedactionOptions(custom_terms=tuple(terms), profile=profile)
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
    if wheel:
        if terms and (options._term_index is not None) != (scanner == "native-wheel"):
            raise RuntimeError("Unexpected dictionary engine")
    elif terms and matcher != "Python":
        # Keep the original one-document benchmark interface independent
        # of the package's choice of default matcher and window size.
        def custom_spans(text, options):
            for last, length in engine.iter(text):
                yield Span(last + 1 - length, last + 1, Label.CUSTOM)

        _rules._custom_spans = custom_spans
    elif options._term_index is not None:
        raise RuntimeError("Unexpected term index")

    method = _rules.redact_text if action == "text" else redact_structured
    prepared = (
        [redact_structured(t, options) for t in texts] if action == "restore" else []
    )

    def run():
        if prepared:
            for result in prepared:
                result.restore(result.redacted_text)
                result.summary()
        else:
            for text in texts:
                method(text, options)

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
        if wheel:
            if _rules.redact_text(text, options) != result.redacted_text:
                raise RuntimeError("Text-only output changed")
            digest.update(json.dumps(result.summary()).encode())
        digest.update(json.dumps(result.to_dict(), ensure_ascii=False).encode())
    print(digest.hexdigest(), flush=True)


def compare(cpu_index, zig, wheels=None, portable=False):
    inputs = package_workloads() if wheels else workloads()
    matchers = ["Python", "C", "Rust"]
    if zig:
        matchers.append("Zig")
    modes = list(itertools.product(("Python", "C++"), matchers))
    if wheels:
        modes = [
            ("portable-wheel" if portable else "native-wheel", str(w.resolve()))
            for w in wheels
        ]

    def key(scanner, matcher):
        return Path(matcher).name if wheels else f"{scanner} + {matcher}"

    rounds = 8 if wheels else len(modes)
    runs = {key(s, m): {name: [] for name in inputs} for s, m in modes}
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
                workers[key(scanner, matcher)] = child
                child.stdin.write(json.dumps(payload).encode() + b"\n")
                child.stdin.flush()
                if child.stdout.readline().strip() != b"ready":
                    raise RuntimeError("Worker could not start")
            for round_id in range(rounds):
                # Each worker occupies each position once. Adjacent pairs
                # are balanced across rounds as well (Williams design).
                for i in range(len(modes)):
                    position = (i + 1) // 2 if i % 2 else -(i // 2)
                    scanner, matcher = modes[(round_id + position) % len(modes)]
                    mode = key(scanner, matcher)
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
                f"{name}: {rounds * len(modes)} trials verified",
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
    dependencies = ["psutil"]
    if not portable:
        dependencies.extend(("google-re2", "ahocorasick-rs"))
    if not wheels:
        dependencies.extend(("veilspan", "pyahocorasick"))
    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "cpu_index": cpu_index,
        "packages": {name: version(name) for name in dependencies},
        "wheel_sha256": {
            w.name: hashlib.sha256(w.read_bytes()).hexdigest() for w in wheels or []
        },
        "portable": portable,
        "documents_per_pass": {
            name: len(payload[0]) for name, payload in inputs.items()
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
    comparison = parser.add_mutually_exclusive_group()
    comparison.add_argument(
        "--zig", help="Path to the locally compiled zig_terms shared library."
    )
    comparison.add_argument(
        "--wheels",
        type=Path,
        nargs=2,
        metavar=("BASE", "NEW"),
        help="Compare two trusted Veilspan wheels in isolated processes.",
    )
    parser.add_argument(
        "--portable", action="store_true", help="Disable native helpers in both wheels."
    )
    parser.add_argument("--worker", nargs=2, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        worker(*args.worker, args.cpu, args.zig)
    else:
        if args.portable and not args.wheels:
            parser.error("--portable requires --wheels")
        if args.wheels and (
            args.wheels[0].name == args.wheels[1].name
            or any(not w.is_file() or w.suffix != ".whl" for w in args.wheels)
        ):
            parser.error("Select two wheels with distinct filenames")
        print(
            json.dumps(
                compare(args.cpu, args.zig, args.wheels, args.portable), indent=2
            )
        )
