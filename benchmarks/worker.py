"""Isolated detector runner. Only the parent sees gold spans. Never log raw text."""

import json
import sys
from contextlib import ExitStack
from importlib.metadata import version
from time import perf_counter_ns

import psutil


def presidio_engine():
    """Use identical English recognizers for detection and full text masking."""
    from presidio_analyzer import AnalyzerEngine
    from presidio_analyzer.nlp_engine import NlpEngineProvider

    engine = NlpEngineProvider(
        nlp_configuration={
            "nlp_engine_name": "spacy",
            "models": [{"lang_code": "en", "model_name": "en_core_web_sm"}],
        }
    ).create_engine()
    return AnalyzerEngine(nlp_engine=engine)


def load_detector(system, stack, metadata):
    if system == "scrubadub":
        import scrubadub

        metadata["scrubadub"] = version("scrubadub")
        scrubber = scrubadub.Scrubber()
        return lambda text: [(i.beg, i.end) for i in scrubber.iter_filth(text)]

    if system in {"presidio", "high_recall"}:
        for dist in ("presidio-analyzer", "spacy", "en-core-web-sm"):
            metadata[dist] = version(dist)
    if system == "presidio":
        analyzer = presidio_engine()
        return lambda text: [
            (i.start, i.end) for i in analyzer.analyze(text=text, language="en")
        ]

    from veilspan import Redact, RedactionOptions

    metadata["veilspan"] = version("veilspan")
    if metadata["veilspan"] != ("0.1.0" if system == "stable" else "0.2.0"):
        raise RuntimeError("Incorrect Veilspan version for this benchmark")
    if system == "structured":
        from veilspan import redact_structured

        return redact_structured

    options = (
        RedactionOptions(high_recall=True)
        if system == "high_recall"
        else RedactionOptions()
    )
    client = stack.enter_context(Redact(default_options=options))
    metadata["cli"] = client.cli_version
    return client.redaction


def resident_mib():
    """RSS snapshot after warm-up. Shared pages may count twice."""
    p = psutil.Process()
    return (
        sum(proc.memory_info().rss for proc in [p, *p.children(recursive=True)]) / 2**20
    )


def main():
    system = sys.argv[1]
    groups = json.load(sys.stdin.buffer)
    metadata = {"python": sys.version.split()[0]}
    out = {"versions": metadata, "sets": {}}
    with ExitStack() as stack:
        start = perf_counter_ns()
        detect = load_detector(system, stack, metadata)
        detect("Email Lee at lee@example.net before 2024-06-29.")
        out["first_ms"] = (perf_counter_ns() - start) / 1e6
        reversible = system not in {"presidio", "scrubadub"}
        for name, texts in groups.items():
            for text in texts[:10]:
                detect(text)
            if "resident_mib" not in out:
                out["resident_mib"] = resident_mib()
            durations = []
            spans = []
            for i, text in enumerate(texts):
                start = perf_counter_ns()
                result = detect(text)
                raw = [item.span for item in result] if reversible else result
                durations.append(perf_counter_ns() - start)
                if reversible and (
                    result.restore(result.redacted_text) != text
                    or any(
                        text[item.start : item.end] != item.original for item in result
                    )
                ):
                    raise RuntimeError(
                        f"Restoration or offset mismatch at {name} row {i}"
                    )
                spans.append(raw)
            out["sets"][name] = {"ns": durations, "spans": spans}
            if name.endswith("_expanded"):
                print(
                    f"  {name}: {len(texts):,} documents, "
                    f"{len(texts) * 1e9 / sum(durations):.1f} docs/s",
                    file=sys.stderr,
                    flush=True,
                )
    json.dump(out, sys.stdout, separators=(",", ":"))


if __name__ == "__main__":
    main()
