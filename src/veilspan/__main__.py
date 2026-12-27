"""Optional first-run setup without sending user data to a detector."""

import argparse
import logging

from . import Redact, RedactionOptions


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m veilspan")
    parser.add_argument(
        "command", choices=["setup"], help="Prepare the local runtime and model"
    )
    parser.add_argument(
        "--backend",
        choices=["desertant", "python"],
        default="desertant",
        help="Choose python to check local rules without the Desert Ant CLI",
    )
    parser.add_argument(
        "--high-recall",
        action="store_true",
        help="Also prepare the optional English detector",
    )
    args = parser.parse_args()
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
