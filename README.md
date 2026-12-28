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

On 5,000 synthetic records, async batches of 100 kept the longest gap between event-loop checks near 3 ms. The synchronous loop blocked those checks for 138 ms. Throughput varied enough between runs to reverse their order.

| Method | Records/s | Longest gap between event-loop checks |
| --- | ---: | ---: |
| Synchronous loop | 36,109 | 138.5 ms |
| Async, one record | 7,345 | 2.4 ms |
| Async, batches of 32 | 35,320 | 3.0 ms |
| Async, batches of 100 | 41,590 | 3.0 ms |

Medians of five 0.3.0 runs on Windows and Python 3.14 with local rules. The timer requested a callback every 2 ms. The gap measures responsiveness during the full stream. [CPU, memory and reproducible benchmarks](https://github.com/sanketpatel32/veilspan/tree/main/benchmarks#asyncio).

## How fast is redaction?

On [15,752 English documents](https://sanketpatel32.github.io/veilspan/benchmarks/), Veilspan 0.3.0 Structured processed a median **6,928 documents/s** across six warm runs. Rates ranged from 2,835 to 7,685 documents/s. Balanced had the highest exact F1 at 64.93%. High Recall found the most labeled values, with more extra masking.

The [0.3.0 short-message comparison](https://sanketpatel32.github.io/veilspan/benchmarks/?sample=short) used 120 English messages with 431 labeled values. Structured matched 257 values exactly, up from 219 on the [same messages with 0.2.0](https://sanketpatel32.github.io/veilspan/benchmarks/?sample=short&version=0.2.0). High Recall found the most values and masked more unrelated text. Speed varied across three warm runs on one Windows PC.

| Tool | Messages/s | Median | p95 | Recall | Exact F1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Veilspan Structured 0.3.0 | 12,851.7 | 0.081 ms | 0.385 ms | 59.63% | 65.06% |
| scrubadub 2.0.1 | 684.6 | 0.421 ms | 5.712 ms | 10.90% | 18.91% |
| Veilspan Balanced 0.3.0 | 58.6 | 16.063 ms | 29.008 ms | 68.21% | 64.97% |
| Veilspan 0.1.0 | 50.4 | 18.333 ms | 35.463 ms | 31.55% | 34.92% |
| Presidio 2.2.366 + spaCy small | 47.9 | 17.165 ms | 46.850 ms | 48.49% | 38.60% |
| Veilspan High Recall 0.3.0 | 41 | 20.766 ms | 46.396 ms | 73.09% | 54.55% |

For the [CSV example](https://github.com/sanketpatel32/veilspan/blob/main/examples/batch_csv.py), keeping one Balanced client open for 120 messages took 1.68 seconds. Reopening it per row took 9.59 seconds. In a separate test of 431 standalone fields, using a single complete rule match to skip inference saved 155 model calls and increased throughput by 1.66×. Keep prose intact so the model can use context.

## Accuracy and privacy

On those 15,752 development documents, Structured matched 38,772 of 81,100 labeled spans exactly, up from 31,308 in 0.2.0. It also masked 1.04% of characters outside the labels, up from 0.90%. Free-form names, addresses and unfamiliar formats can remain visible. [See the methodology and performance measurements](https://github.com/sanketpatel32/veilspan/tree/main/benchmarks) before choosing a mode.

- Check output on representative examples. A successful call or an empty summary does not guarantee anonymity.
- Keep input, custom terms, result objects and `to_dict()` output private. A draft can invent placeholders. Restore only after checking both the draft and its recipient.
- Stop on errors. Never send the original text as a fallback.

## Project

For coding assistants, [llms.txt](https://github.com/sanketpatel32/veilspan/blob/main/llms.txt) and [llm.txt](https://github.com/sanketpatel32/veilspan/blob/main/llm.txt) contain the same versioned API guidance and tested examples.

[Contributing](https://github.com/sanketpatel32/veilspan/blob/main/CONTRIBUTING.md) · [Get help](https://github.com/sanketpatel32/veilspan/blob/main/SUPPORT.md) · [Report a security issue](https://github.com/sanketpatel32/veilspan/blob/main/SECURITY.md) · [Code of conduct](https://github.com/sanketpatel32/veilspan/blob/main/CODE_OF_CONDUCT.md)

Veilspan is an independent [Apache 2.0](https://github.com/sanketpatel32/veilspan/blob/main/LICENSE) project. See [NOTICE](https://github.com/sanketpatel32/veilspan/blob/main/NOTICE) for third-party components.

The default model integration is powered by [Desert Ant Labs](https://desertant.com). Their [license](https://license.desertant.com/), [terms](https://license.desertant.com/terms) and [attribution requirements](https://license.desertant.com/attribution) apply. The single-user CLI performs license checks. Keep this integration out of multi-user servers and consult the publisher before deployment.
