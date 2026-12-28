# Veilspan releases

## 0.3.0

[PyPI](https://pypi.org/project/veilspan/0.3.0/) · [Python and CLI reference](https://github.com/sanketpatel32/veilspan/blob/v0.3.0/index.md) · [Examples](https://github.com/sanketpatel32/veilspan/tree/v0.3.0/examples) · [Changes from 0.2.0](https://github.com/sanketpatel32/veilspan/compare/v0.2.0...v0.3.0)

- Filter UTF-8 text, lines and JSON Lines with `veilspan redact`. Use `redact_text` for a string or `redact_structured` for a reversible result.
- Stream bounded batches with `iter_redact`, or await `AsyncRedact` calls with a configurable waiting queue. See the [asyncio guide](index.md#asyncio) for cancellation behavior.
- Mask exact custom terms and recognize more names, dates, payment fields, IDs and credentials. Set `max_chars` to limit individual inputs.
- Supported CPython installations include C++ and Rust helpers by default. The [portable Python command](https://github.com/sanketpatel32/veilspan/releases/tag/v0.3.0) runs without those dependencies.

**Upgrading from 0.2.0** — Existing clients keep their backend. New matches can change labels, boundaries and placeholder numbers. Review sample output and keep each restoration map with its original document. The model integration has [separate deployment requirements](index.md#model-setup-and-troubleshooting).

The stable release uses RC5's redaction code. [Performance measurements](https://github.com/sanketpatel32/veilspan/tree/v0.3.0/benchmarks#rc5-performance) identify the tested builds. The candidate notes below record the changes during development.

## 0.3.0rc5 (release candidate)

- Skip irrelevant scans on more Unicode messages. Keep the full Python path for non-ASCII decimal digits, isolated surrogates and letters where case matching differs.
- Process disjoint emails in one pass when no competing matches or literal placeholders are possible. Keep the usual merge logic for custom terms and overlapping detectors.
- Share searches across similarly formatted custom terms when the Rust matcher is unavailable. Use direct literal searches for diverse, long or highly repetitive inputs.
- Reduce work for single matches, repeated field checks, payment validation, restoration and summaries. No additional runtime dependencies are needed.

## 0.3.0rc4 (release candidate)

- Await `async_redact_text` or `async_redact_structured` for one message. Synchronous callers still avoid importing asyncio.
- Use `async with AsyncRedact(...)` for a reusable client. Bound the waiting queue with `max_pending` and consume synchronous or asynchronous sources in order with `async for`.
- Cancellation before admission skips work. A submitted operation retains its slot until completion, and closing the client drains active work. Read the [asyncio guide](index.md#asyncio) before setting deadlines.
- The two coding references now ship with the source distribution. Documentation tests verify version, output and consistency.

## 0.3.0rc3 (release candidate)

- Use `veilspan redact` after installation. The same commands still work with `python -m veilspan`.
- Mask names in more intake forms, personal introductions and customer records. Recognize dates such as “29th day of February, 2024”.
- Mask card-shaped values in explicit payment fields even if a digit was mistyped. Bare card candidates still require a valid checksum. Review field boundaries and placeholder numbering when upgrading.
- Skip more irrelevant phone, date, address, age and name scans on ASCII input. The portable command now produces reproducible archives from identical sources.

## 0.3.0rc2 (release candidate)

- Use `redact_text(text, options=None)` to return just the masked string. The CLI takes this path unless `--summary` is requested. Streaming commands now emit records individually and reuse duplicates within the configured batch.
- Detect labeled account numbers, routing fields and common HTTP session cookies. Review placeholder numbering before upgrading.
- Avoid redundant scans on simple messages and reduce temporary allocations when ordering matches. Large field and age expressions compile on first use, so the first request for a particular rule can take longer.

## 0.3.0rc1 (release candidate)

- Start local rules without loading the model process, thread pool or dictionary matcher. A single-file Python CLI is available from `python tools/build_portable.py`.
- Installations on supported CPython systems now include C++ RE2 and Rust Aho-Corasick by default. The preview `fast` extra remains valid. Pure Python rules still work without native libraries.
- Detect more names after greetings and personal cues, selected links, labeled SSNs with spaces or no separators, dotted dates and prefixed account codes.
- Process a single selected string field from JSON Lines with `--jsonl FIELD`. Bound individual inputs with `--max-chars` or `RedactionOptions(max_chars=...)`. Control stream buffering with `--batch-size`.
- Include queue time in model request deadlines, reject malformed responses and keep invalid response contents out of error messages.
- Stream independent records with `client.iter_redact(texts, batch_size=100)`. The client retains one batch at a time and reuses exact repeats within it.
- Mask exact, case-sensitive substrings with `RedactionOptions(custom_terms=("Project Maple",))` and the new `CUSTOM` label.
- Run `python -m veilspan redact` offline on UTF-8 standard input. Select a profile, labels or a private terms file, process independent lines and request aggregate counts.
- Skip unnecessary detector scans, release candidates during masking and share repeated values within a result. Each batch result still has its own item list.

### Upgrading from 0.2.0

Existing client calls keep their backend. Extra detections can change token numbers, labels and boundaries. Review output snapshots before deploying. Restore old drafts only with the original mapping. The input limit defaults to unlimited for compatibility. The version is available from `veilspan.__version__` and `python -m veilspan --version`.

## 0.2.0

[PyPI](https://pypi.org/project/veilspan/0.2.0/) · [Installation guide](https://sanketpatel32.github.io/veilspan/guide/) · [Examples](https://github.com/sanketpatel32/veilspan/tree/v0.2.0/examples) · [Changes from 0.1.0](https://github.com/sanketpatel32/veilspan/compare/v0.1.0...v0.2.0)

- Mask one string with `redact_structured(text)` or batch records with `Redact(backend="python")`. Both run offline after installation without a CLI or model.
- Use local rules alongside the default Desert Ant model. The optional `high-recall` extra adds English analysis with Presidio and spaCy.
- Recognize more ages, birthdays, international phone numbers, network addresses, labeled identifiers and credentials. Healthcare and finance profiles add matching for domain-specific fields.
- Count detections with `result.summary()`, inspect sources and offsets, and restore replies without expanding placeholders inside original values.
- Prepare model dependencies using `python -m veilspan setup`. On supported platforms Veilspan can download and verify the CLI automatically.

### Migrating from 0.1.0

Run `python -m pip install --upgrade veilspan`. Existing `Redact()` and `Redact.from_pretrained()` calls still use Desert Ant. They now include additional rules, so review new labels, token numbering and output snapshots before rollout. Always restore a draft with its original result. Never reconstruct its mapping by processing the text again.

If your environment prohibits downloads, use the Python backend without extras. For the model, provide the CLI via `VEILSPAN_CLI` and set `VEILSPAN_AUTO_DOWNLOAD=0` to disable Veilspan’s own downloads. The CLI manages its own model and license checks. Review [runtime and deployment requirements](https://sanketpatel32.github.io/veilspan/guide/#runtime).

The [benchmark report](https://sanketpatel32.github.io/veilspan/benchmarks/) identifies the builds used in each study. Those measurements predate publication and include development data.

## 0.1.0

[PyPI](https://pypi.org/project/veilspan/0.1.0/) · [Original guide](https://github.com/sanketpatel32/veilspan/blob/v0.1.0/README.md)

The first release provided a Python client for the separately installed Desert Ant CLI, label filters and local placeholder restoration.
