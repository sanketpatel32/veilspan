# Veilspan

[![PyPI](https://img.shields.io/pypi/v/veilspan.svg)](https://pypi.org/project/veilspan/)
[![Python versions](https://img.shields.io/pypi/pyversions/veilspan.svg)](https://pypi.org/project/veilspan/)
[![Tests](https://github.com/sanketpatel32/veilspan/actions/workflows/test.yml/badge.svg)](https://github.com/sanketpatel32/veilspan/actions/workflows/test.yml)
[![License](https://img.shields.io/badge/license-Apache--2.0-513bea.svg)](https://github.com/sanketpatel32/veilspan/blob/main/LICENSE)

Replace personal data in text with numbered placeholders. Run the rules locally, review the masked text, and restore the original values in a trusted reply.

[Playground](https://sanketpatel32.github.io/veilspan/) · [Python and CLI reference](https://github.com/sanketpatel32/veilspan/blob/main/index.md) · [Examples](https://github.com/sanketpatel32/veilspan/tree/main/examples) · [Benchmarks](https://github.com/sanketpatel32/veilspan/tree/main/benchmarks) · [Changelog](https://github.com/sanketpatel32/veilspan/blob/main/CHANGELOG.md)

## Quickstart

Install Veilspan **0.3.0** with Python 3.10 or newer. This example runs offline after installation.

```sh
uv add veilspan
```

Or use pip in an active virtual environment.

```sh
python -m pip install --upgrade veilspan
```

```python
from veilspan import redact_structured

ticket = redact_structured("Send the receipt to maya@example.org.")
print(ticket.redacted_text)
print(ticket.restore("Receipt sent to [EMAIL_1]."))
```

```text
Send the receipt to [EMAIL_1].
Receipt sent to maya@example.org.
```

The first line is what you review before sharing. The second contains private data again. Keep the result with its ticket. Each document starts numbering at 1, so the same placeholder in another ticket can refer to someone else.

## Use the command line

The command-line filter, streaming and asyncio require Veilspan 0.3 or newer. Check your version and run the offline self-test. In a uv project, prefix each command with `uv run`.

```sh
veilspan --version
veilspan setup --backend python
```

### Filter logs in a shell

```sh
echo "Reply to lee@example.org" | veilspan redact
```

```text
Reply to [EMAIL_1]
```

Use `veilspan redact --lines` for independent log lines. For JSON Lines, choose the only field you want to emit. In a POSIX shell, run the following command to mask the `message` field and write aggregate counts to standard error.

```sh
veilspan redact --jsonl message --max-chars 65536 --summary < events.jsonl > review.jsonl
```

The line limit includes the newline. A malformed or oversized record stops the command. Earlier records may already be in the output file. Check the exit status before using it. Keep multiline values such as private keys together in document mode.

### Return just the masked text

```python
from veilspan import RedactionOptions, redact_text

options = RedactionOptions(custom_terms=("Project Maple",))
print(redact_text("Project Maple owner: sam@example.org", options))
```

```text
[CUSTOM_1] owner: [EMAIL_1]
```

Use `redact_text` when you can discard the mapping. Custom terms match exact, case-sensitive substrings. For offsets, restoration or counts without values, use `redact_structured` and inspect `result.items`, `result.restore(...)` or `result.summary()`.

### Keep an event loop responsive

In an async handler, use `await async_redact_text(text)` when you only need a string. Use `AsyncRedact` for a reusable client with a queue limit.

```python
import asyncio
from veilspan import AsyncRedact

async def main():
    async with AsyncRedact(backend="python", max_pending=8) as client:
        result = await client.redaction("Send to ana@example.org")
        print(result.redacted_text)

asyncio.run(main())
```

```text
Send to [EMAIL_1]
```

Use `async for` with `client.iter_redact` to process a file or async generator in order. A full queue raises `asyncio.QueueFull`. Cancellation can leave an active job running until the worker finishes. See [deadlines, cleanup and streaming](https://github.com/sanketpatel32/veilspan/blob/main/index.md#asyncio).

### Use a web framework

The [FastAPI, Django, Flask and Starlette examples](https://github.com/sanketpatel32/veilspan/tree/main/examples/web) accept a single JSON string field and return only masked text. They reject malformed requests without echoing the input. Web frameworks are installed separately. See the [HTTP measurements](https://github.com/sanketpatel32/veilspan/tree/main/benchmarks#http-endpoints) for throughput, latency and memory.

### Process a stream

```python
from veilspan import Redact, RedactionOptions

messages = (f"Contact person{n}@example.org" for n in range(2))
options = RedactionOptions(max_chars=65536)
with Redact(backend="python", default_options=options) as client:
    for result in client.iter_redact(messages, batch_size=32):
        print(result.redacted_text)
```

```text
Contact [EMAIL_1]
Contact [EMAIL_1]
```

Pass an iterable of complete messages. The client preserves order and reuses duplicates within a batch. Process each result as it arrives to keep memory bounded. The [CSV example](https://github.com/sanketpatel32/veilspan/blob/main/examples/batch_csv.py) shows how to drop unneeded columns.

## Choose a detector

| For this input | Start with | What runs |
| --- | --- | --- |
| Form fields, receipts, logs and IDs | `redact_structured(text)` or `Redact(backend="python")` | Local rules, no model download |
| Names and places in free text | `Redact()` | Rules and the local Desert Ant model |
| English prose where missed values are costly | `Redact(default_options=RedactionOptions(high_recall=True))` | Adds Presidio and spaCy. More unrelated text can be masked |

Use `profile="healthcare"` or `profile="finance"` in `RedactionOptions` for additional field types. The [reference](https://github.com/sanketpatel32/veilspan/blob/main/index.md) covers labels, downloads, model setup and limits.

Supported CPython installations use C++ RE2 to skip irrelevant rules and Rust for larger custom dictionaries. Both accelerators are separate dependencies. For a single-file filter, download the [portable command and checksums](https://github.com/sanketpatel32/veilspan/releases/tag/v0.3.0) and run `python -I -S veilspan-0.3.0.pyz redact`. The portable rules need only Python.

## How much does async cost?

On a stream of 5,000 short synthetic records, a batch size of 100 kept 96% of synchronous throughput while letting other tasks run. Smaller batches gave the event loop more frequent opportunities to run.

| Method | Records/s | Longest gap between event-loop checks |
| --- | ---: | ---: |
| Synchronous loop | 32,299 | 154.8 ms |
| Async, one record | 7,427 | 2.3 ms |
| Async, batches of 32 | 27,345 | 3.0 ms |
| Async, batches of 100 | 31,115 | 4.8 ms |

Medians of five RC4 runs on Windows and Python 3.14 with local rules. The timer requested a callback every 2 ms. The gap measures responsiveness during the full stream. [CPU, memory and reproducible benchmarks](https://github.com/sanketpatel32/veilspan/tree/main/benchmarks#asyncio).

## How fast is redaction?

On 754 mixed documents, the [last 0.3 release candidate](https://github.com/sanketpatel32/veilspan/tree/main/benchmarks#rc5-performance) processed 51% more documents per second than RC4 and used 31% less CPU time. Peak memory increased by up to 0.61 MiB across the native workloads. Veilspan 0.3.0 uses the same redaction code as RC5.

The [published short-message comparison](https://sanketpatel32.github.io/veilspan/benchmarks/?sample=short) used the **0.2.0 release** on 120 English messages with 431 labeled values. Structured had the highest throughput. High Recall found the most labeled values but masked more unrelated text. The inputs, versions and timing differ from the RC4 stream above.

| Tool | Messages/s | Median | p95 | Recall | Exact F1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Veilspan Structured 0.2.0 | 5,960 | 0.133 ms | 0.412 ms | 50.81% | 59.35% |
| scrubadub 2.0.1 | 2,881.8 | 0.203 ms | 1.368 ms | 10.90% | 18.91% |
| Presidio 2.2.366 + spaCy small | 101.1 | 8.631 ms | 20.588 ms | 48.49% | 38.60% |
| Veilspan 0.1.0 | 73.8 | 12.458 ms | 21.703 ms | 31.55% | 34.92% |
| Veilspan Balanced 0.2.0 | 73.4 | 12.097 ms | 22.198 ms | 62.65% | 59.73% |
| Veilspan High Recall 0.2.0 | 49.8 | 18.260 ms | 39.205 ms | 71.93% | 53.73% |

For the [CSV example](https://github.com/sanketpatel32/veilspan/blob/main/examples/batch_csv.py), keeping one Balanced client open for 120 messages took 1.82 seconds. Reopening it per row took 9.06 seconds. In a separate test of 431 standalone fields, using a single complete rule match to skip inference saved 146 model calls and increased throughput by 1.67×. Keep prose intact so the model can use context.

## Accuracy and privacy

On 15,752 English development documents, the RC3 local rules matched 38,772 of 81,100 labeled spans exactly. Free-form names, addresses and unfamiliar formats can remain visible. [See the methodology and performance measurements](https://github.com/sanketpatel32/veilspan/tree/main/benchmarks) before choosing a mode.

- Check output on representative examples. A successful call or an empty summary does not guarantee anonymity.
- Keep input, custom terms, result objects and `to_dict()` output private. A draft can invent placeholders. Restore only after checking both the draft and its recipient.
- Stop on errors. Never send the original text as a fallback.

## Project

For coding assistants, [llms.txt](https://github.com/sanketpatel32/veilspan/blob/main/llms.txt) and [llm.txt](https://github.com/sanketpatel32/veilspan/blob/main/llm.txt) contain the same versioned API guidance and tested examples.

[Contributing](https://github.com/sanketpatel32/veilspan/blob/main/CONTRIBUTING.md) · [Get help](https://github.com/sanketpatel32/veilspan/blob/main/SUPPORT.md) · [Report a security issue](https://github.com/sanketpatel32/veilspan/blob/main/SECURITY.md) · [Code of conduct](https://github.com/sanketpatel32/veilspan/blob/main/CODE_OF_CONDUCT.md)

Veilspan is an independent [Apache 2.0](https://github.com/sanketpatel32/veilspan/blob/main/LICENSE) project. See [NOTICE](https://github.com/sanketpatel32/veilspan/blob/main/NOTICE) for third-party components.

The default model integration is powered by [Desert Ant Labs](https://desertant.com). Their [license](https://license.desertant.com/), [terms](https://license.desertant.com/terms) and [attribution requirements](https://license.desertant.com/attribution) apply. The single-user CLI performs license checks. Keep this integration out of multi-user servers and consult the publisher before deployment.
