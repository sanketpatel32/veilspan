"""Time a complete masked string. Extract detector offsets outside the timer."""

import hashlib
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


def load_redactor(system, stack, metadata):
    """Return a masking call and an untimed reader of original-text spans."""
    if system == "scrubadub":
        import scrubadub

        metadata["scrubadub"] = version("scrubadub")
        scrubber = scrubadub.Scrubber()
        # clean() only returns text. Ask for the positions separately.
        return (
            lambda text: (scrubber.clean(text), None),
            lambda text, _: [(i.beg, i.end) for i in scrubber.iter_filth(text)],
        )

    if system in {"presidio", "high_recall"}:
        for dist in ("presidio-analyzer", "spacy", "en-core-web-sm"):
            metadata[dist] = version(dist)
    if system == "presidio":
        from presidio_anonymizer import AnonymizerEngine

        metadata["presidio-anonymizer"] = version("presidio-anonymizer")
        analyzer = presidio_engine()
        anonymizer = AnonymizerEngine()

        def anonymize(text):
            matches = analyzer.analyze(text=text, language="en")
            masked = anonymizer.anonymize(text=text, analyzer_results=matches)
            return masked.text, matches

        return anonymize, lambda _, matches: [(i.start, i.end) for i in matches]

    from veilspan import Redact, RedactionOptions

    metadata["veilspan"] = version("veilspan")
    if metadata["veilspan"] != ("0.1.0" if system == "stable" else "0.3.0"):
        raise RuntimeError("Incorrect Veilspan version for this benchmark")
    if system != "stable":
        for dist in ("google-re2", "ahocorasick-rs"):
            metadata[dist] = version(dist)
    if system == "structured":
        from veilspan import redact_structured

        detect = redact_structured
    else:
        options = (
            RedactionOptions(high_recall=True)
            if system == "high_recall"
            else RedactionOptions()
        )
        client = stack.enter_context(Redact(default_options=options))
        metadata["cli"] = client.cli_version
        detect = client.redaction

    def mask(text):
        result = detect(text)
        return result.redacted_text, result

    def verify(text, result):
        if result.restore(result.redacted_text) != text or any(
            text[item.start : item.end] != item.original for item in result
        ):
            raise RuntimeError("Restoration or offset mismatch")
        return [item.span for item in result]

    return mask, verify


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
        redact, offsets = load_redactor(system, stack, metadata)
        redact("Email Lee at lee@example.net before 2024-06-29.")
        out["first_ms"] = (perf_counter_ns() - start) / 1e6
        for name, texts in groups.items():
            for text in texts[:10]:
                redact(text)
            if "resident_mib" not in out:
                out["resident_mib"] = resident_mib()
            durations = []
            spans = []
            outputs = hashlib.sha256()
            for i, text in enumerate(texts):
                start = perf_counter_ns()
                masked, result = redact(text)
                durations.append(perf_counter_ns() - start)
                if not isinstance(masked, str) or not masked.strip():
                    raise RuntimeError(f"Missing masked text at {name} row {i}")
                outputs.update(hashlib.sha256(masked.encode()).digest())
                spans.append(offsets(text, result))
            out["sets"][name] = {
                "ns": durations,
                "spans": spans,
                "outputs": outputs.hexdigest(),
            }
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
