"""Offline text redaction and optional model setup."""

import argparse
import json
import sys
from collections import Counter
from collections.abc import Iterator
from io import TextIOWrapper

from . import (
    Label,
    Redact,
    RedactionOptions,
    RedactionResult,
    __version__,
    redact_structured,
    redact_text,
)
from ._credentials import _PEM


def _options(args: argparse.Namespace) -> RedactionOptions:
    terms: tuple[str, ...] = ()
    if args.terms_file is not None:
        if args.label and Label.CUSTOM not in args.label:
            raise ValueError("Include --label CUSTOM when filtering with --terms-file")
        try:
            with open(args.terms_file, encoding="utf-8-sig") as file:
                terms = tuple(line.removesuffix("\n") for line in file)
        except (OSError, UnicodeError):
            raise ValueError("Cannot read --terms-file as UTF-8") from None
        if not terms:
            raise ValueError("--terms-file is empty")
    elif args.label and Label.CUSTOM in args.label:
        raise ValueError("--label CUSTOM requires --terms-file")
    return RedactionOptions(
        profile=args.profile or "general", labels=args.label, custom_terms=terms
    )


def _positive(value: str) -> int:
    size = int(value)
    if not 0 < size < sys.maxsize:
        raise argparse.ArgumentTypeError(
            "expected a positive size smaller than sys.maxsize"
        )
    return size


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    record = dict(pairs)
    if len(record) != len(pairs):
        raise ValueError("Duplicate key")
    return record


def _invalid_constant(value: str) -> None:
    raise ValueError("Nonstandard JSON number")


def _records(args: argparse.Namespace) -> Iterator[str]:
    # Read one extra character so a size limit can never truncate a secret.
    size = args.max_chars + 1 if args.max_chars else -1
    if not args.lines and not args.jsonl:
        text = sys.stdin.read(size)
        if len(text) == size:
            raise SystemExit("Document exceeds --max-chars.")
        yield text
        return
    line_number = 0
    while line := sys.stdin.readline(size):
        line_number += 1
        if len(line) == size:
            raise SystemExit(f"Line {line_number} exceeds --max-chars.")
        if args.jsonl:
            try:
                record = json.loads(
                    line,
                    object_pairs_hook=_unique_object,
                    parse_constant=_invalid_constant,
                )
                value = record[args.jsonl]
                if not isinstance(value, str):
                    raise TypeError("Expected a string")
            except (KeyError, TypeError, ValueError, RecursionError):
                raise SystemExit(
                    f"Invalid JSON record or missing string field on line {line_number}."
                ) from None
            yield value
        else:
            yield line


def _redact(options: RedactionOptions, args: argparse.Namespace) -> None:
    # Preserve CRLF and unterminated final lines, including on Windows pipes.
    for stream in (sys.stdin, sys.stdout):
        if isinstance(stream, TextIOWrapper):
            stream.reconfigure(encoding="utf-8", errors="strict", newline="")
    by_label: Counter[str] = Counter()
    by_source: Counter[str] = Counter()
    masked = 0
    redact = redact_structured if args.summary else redact_text
    batch_size = args.batch_size or 100
    batch: dict[str, RedactionResult | str] = {}
    for i, text in enumerate(_records(args)):
        if args.lines and "PRIVATE KEY-----" in text and _PEM.search(text):
            raise SystemExit("Private key marker found. Run again without --lines.")
        if i % batch_size == 0:
            batch.clear()
        result = batch.get(text)
        if result is None:
            result = redact(text, options)
            if batch_size > 1:
                batch[text] = result
        if isinstance(result, RedactionResult):
            for item in result:
                by_label[item.label.value] += 1
                by_source[item.source] += 1
                masked += item.end - item.start
            output = result.redacted_text
        else:
            output = result
        if args.jsonl:
            # Only the selected field may leave the process.
            if "PRIVATE KEY-----" in output and _PEM.search(output):
                raise SystemExit("Unmasked private key marker in JSON record.")
            print(json.dumps({args.jsonl: output}))
        else:
            sys.stdout.write(output)
    if args.summary:
        counts = {
            "detections": sum(by_label.values()),
            "characters_masked": masked,
            "by_label": by_label,
            "by_source": by_source,
        }
        print(json.dumps(counts), file=sys.stderr)


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="veilspan",
        description="Mask personal data in UTF-8 text with local rules.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples\n"
            "  veilspan redact < note.txt\n"
            "  veilspan redact --jsonl message --summary < events.jsonl\n"
            "  veilspan setup --backend python\n\n"
            "Review output before sharing it. Only setup can download models."
        ),
    )
    parser.add_argument(
        "--version", action="version", version=f"veilspan {__version__}"
    )
    # Keep accepting setup options on either side of the command.
    parser.add_argument(
        "command",
        choices=["redact", "setup"],
        help="Redact standard input or prepare a backend.",
    )
    redact = parser.add_argument_group(
        "redact", "Mask UTF-8 stdin offline and write the result to stdout."
    )
    redact.add_argument(
        "--profile",
        choices=["general", "healthcare", "finance"],
        help="Select field rules (default general).",
    )
    redact.add_argument(
        "--label",
        action="append",
        type=Label.from_str,
        metavar="LABEL",
        help="Mask only this label, e.g. EMAIL. Repeat for additional labels.",
    )
    redact.add_argument(
        "--terms-file",
        metavar="PATH",
        help="Mask exact, case-sensitive values from a UTF-8 file, one per line.",
    )
    mode = redact.add_mutually_exclusive_group()
    mode.add_argument(
        "--lines",
        action="store_true",
        help="Treat lines as independent records. Cannot detect multiline values. "
        "Rejects private key markers.",
    )
    mode.add_argument(
        "--jsonl",
        metavar="FIELD",
        help="Read JSON objects, one per line. Output only this masked string field.",
    )
    redact.add_argument(
        "--max-chars",
        type=_positive,
        help="Reject a document or input line over this many characters, including line endings.",
    )
    redact.add_argument(
        "--batch-size",
        type=_positive,
        help="Reuse repeated records in groups of this size (default 100).",
    )
    redact.add_argument(
        "--summary", action="store_true", help="Write aggregate JSON counts to stderr."
    )
    setup = parser.add_argument_group("setup", "Prepare the local runtime and model.")
    setup.add_argument(
        "--backend",
        choices=["desertant", "python"],
        help="Check local rules with python or prepare the Desert Ant model (default).",
    )
    setup.add_argument(
        "--high-recall",
        action="store_true",
        help="Also prepare the optional English detector.",
    )
    args = parser.parse_args()
    if args.command == "redact":
        if args.backend or args.high_recall:
            parser.error("--backend and --high-recall are only available with setup")
        if args.jsonl is not None and not args.jsonl.strip():
            parser.error("--jsonl requires a nonblank field name")
        if args.batch_size and not (args.lines or args.jsonl):
            parser.error("--batch-size requires --lines or --jsonl")
        try:
            options = _options(args)
        except ValueError as error:
            parser.error(str(error))
        try:
            _redact(options, args)
        except (OSError, UnicodeError) as error:
            parser.exit(
                1,
                f"Redaction failed. Check UTF-8 input and output ({type(error).__name__}).\n",
            )
        return
    if (
        args.profile
        or args.label
        or args.terms_file is not None
        or args.lines
        or args.jsonl is not None
        or args.max_chars
        or args.batch_size
        or args.summary
    ):
        parser.error("Redaction options require the redact command")
    args.backend = args.backend or "desertant"
    _setup(args, parser)


def _setup(args: argparse.Namespace, parser: argparse.ArgumentParser) -> None:
    import logging

    logging.basicConfig(level=logging.ERROR, format="%(message)s")
    logging.getLogger("veilspan").setLevel(logging.INFO)
    if args.backend == "desertant":
        print(
            "Preparing Desert Ant Redact. Terms: https://license.desertant.com/terms",
            flush=True,
        )
    try:
        options = RedactionOptions(high_recall=args.high_recall)
        with Redact(
            backend=args.backend, default_options=options, timeout=600
        ) as client:
            sample = "Contact test@example.org."
            result = client.redaction(sample)
            if (
                "@" in result.redacted_text
                or result.restore(result.redacted_text) != sample
            ):
                raise RuntimeError("The synthetic email check failed.")
            if args.backend == "python":
                extra = " and English analyzer" if args.high_recall else ""
                print(f"Python rules{extra} ready. No Desert Ant CLI used.")
            else:
                mode = "High Recall" if args.high_recall else "Balanced"
                print(
                    f"{mode} ready. Powered by Desert Ant Labs (CLI {client.cli_version})."
                )
    except (OSError, RuntimeError) as error:
        parser.exit(1, f"Setup failed. {error}\n")


if __name__ == "__main__":
    main()
