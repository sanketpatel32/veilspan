# Veilspan

Mask personal data in Python before sharing a support ticket, log or AI prompt. Veilspan replaces detected values with placeholders like `[EMAIL_1]`. You can put the original details back into a trusted reply on your own machine.

[Try the playground](https://sanketpatel32.github.io/veilspan/) · [Python guide](https://sanketpatel32.github.io/veilspan/guide/) · [Working examples](https://github.com/sanketpatel32/veilspan/tree/v0.2.0/examples) · [API reference](https://github.com/sanketpatel32/veilspan/blob/v0.2.0/index.md) · [Benchmarks](https://sanketpatel32.github.io/veilspan/benchmarks/)

## Install and try it

Use Python 3.10 or later. The example below runs offline after installation, with no CLI, model or third-party Python dependency.

```sh
python -m pip install --upgrade veilspan
```

```python
from veilspan import redact_structured

text = "Please email maya@example.org about the refund."
result = redact_structured(text)
print(result.redacted_text)

draft = "I sent the receipt to [EMAIL_1]."
print(result.restore(draft))
```

```text
Please email [EMAIL_1] about the refund.
I sent the receipt to maya@example.org.
```

The first line is the message to **review before sharing**. The second line contains private data again. Veilspan never sends a prompt or generates a reply. The draft above stands in for a response you have checked.

Keep the result object private. It holds the original values and the mapping. A reply can invent or repeat placeholders, so restore only with the matching result and only for a recipient allowed to see those details.

## What are you working on?

| Task | Start here |
| --- | --- |
| Send a customer issue to an AI assistant | [Mask a ticket and restore the draft](https://sanketpatel32.github.io/veilspan/#support) |
| Share an error report | [Inspect IP addresses and credentials in a log](https://sanketpatel32.github.io/veilspan/guide/#logs) |
| Prepare a CSV export for review | [Batch messages without copying other columns](https://github.com/sanketpatel32/veilspan/blob/v0.2.0/examples/batch_csv.py) |
| Write a JSON event | [Choose which fields leave your app](https://sanketpatel32.github.io/veilspan/guide/#json) |
| Review intake or billing notes | [Use the healthcare and finance profiles](https://sanketpatel32.github.io/veilspan/guide/#healthcare) |
| Process names in prose or meeting notes | [Set up a local model](https://sanketpatel32.github.io/veilspan/guide/#balanced) |

### Process multiple records

```python
from veilspan import Redact

tickets = ["Email ana@example.org.", "Email lee@example.org."]
with Redact(backend="python") as client:
    results = client.redact_many(tickets)

for result in results:
    print(result.redacted_text)
    assert result.restore(result.redacted_text) == result.original_text
```

Each ticket starts its own mapping. Both messages contain `[EMAIL_1]` after masking, but each restores a different address. Keep each result with its own record. The client preserves input order and reuses exact duplicates during that batch. Process large files in chunks as in the [CSV example](https://github.com/sanketpatel32/veilspan/blob/v0.2.0/examples/batch_csv.py).

### Count matches in a log

```python
from veilspan import redact_structured

event = "POST /checkout failed from 192.0.2.42"
event += "\nAuthorization: Bearer demo-token-only"
result = redact_structured(event)
print(result.redacted_text)
print(result.summary()["by_label"])
```

```text
POST /checkout failed from [IP_ADDRESS_1]
Authorization: Bearer [AUTH_TOKEN_1]
{'IP_ADDRESS': 1, 'AUTH_TOKEN': 1}
```

Use `summary()` for counts. The original text, `items`, `to_dict()` and restored replies contain sensitive data. A missed value can also remain in `redacted_text`. Use a dedicated secret scanner for credential checks.

### Recognize domain-specific fields

```python
from veilspan import RedactionOptions, redact_structured

options = RedactionOptions(profile="healthcare")
record = "Patient ID: QZ-12901. Age: 34. DOB: 29/02/92."
print(redact_structured(record, options).redacted_text)
```

```text
Patient ID: [PATIENT_ID_1]. Age: [AGE_1]. DOB: [DATE_1].
```

Choose `profile="finance"` for labeled account, routing and transaction details. A payment note such as `Payment ref: PAY-72831. Amount: $48.` becomes `Payment ref: [TRANSACTION_ID_1]. Amount: $48.` See [both profiles](https://github.com/sanketpatel32/veilspan/blob/v0.2.0/examples/profiles.py) and [age and date options](https://sanketpatel32.github.io/veilspan/guide/#ages).

## Which mode should I use?

These are settings of one Python package. Start with the kind of information you need to catch.

| Mode | Use it for | What runs locally |
| --- | --- | --- |
| Structured | Forms, logs and predictable fields. Names in sentences can slip through. | `redact_structured(text)` or `Redact(backend="python")` runs Python rules alone. |
| Balanced | Support conversations, meeting notes and other prose. | `Redact()` combines the rules with the Desert Ant model. |
| High Recall | English documents where a reviewer can check extra masking. | `RedactionOptions(high_recall=True)` adds Presidio and spaCy to the client. |

### Balanced

```python
from veilspan import Redact

with Redact() as client:
    result = client.redaction("Email Anna at anna@example.org.")
    print(result.redacted_text)
```

Reuse a client across messages. On supported systems, the first `Redact()` can fetch a verified CLI from Desert Ant Labs. The CLI manages its own Redact model download and license checks. Run `python -m veilspan setup` to prepare it with a synthetic email. [Supported platforms and offline setup](https://sanketpatel32.github.io/veilspan/guide/#runtime)

### High Recall

```sh
python -m pip install --upgrade "veilspan[high-recall]"
python -m veilspan setup --high-recall
```

```python
from veilspan import Redact, RedactionOptions

options = RedactionOptions(high_recall=True)
with Redact(default_options=options) as client:
    result = client.redaction("Maya Chen at Acme Corp requested a refund.")
    print(result.redacted_text)
```

This adds a local English model and can mask unrelated words. To skip Desert Ant, use [the Python backend with the English analyzer](https://sanketpatel32.github.io/veilspan/guide/#python-english). The High Recall benchmark includes Desert Ant.

## How fast is redaction?

We measured the time to return masked text for 120 short messages from six datasets, with 431 labeled values. Structured was fastest. Balanced had the best exact F1 and High Recall found the most exact matches.

| Tool | Messages/s | Median | P95 | Recall | Exact F1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Veilspan Structured (0.2 preview) | **7,533.5** | **0.107 ms** | **0.344 ms** | 50.81% | 59.35% |
| scrubadub 2.0.1 | 3,068.1 | 0.189 ms | 1.441 ms | 10.90% | 18.91% |
| Microsoft Presidio + spaCy small | 114.4 | 8.122 ms | 20.648 ms | 48.49% | 38.60% |
| Veilspan Balanced (0.2 preview) | 70.5 | 12.337 ms | 23.294 ms | 62.65% | **59.73%** |
| Veilspan 0.1.0 | 60.8 | 13.867 ms | 30.478 ms | 31.55% | 34.92% |
| Veilspan High Recall (0.2 preview) | 52.2 | 18.283 ms | 37.298 ms | **71.93%** | 53.73% |

These are three warm passes on one Windows PC. Messages averaged 275 characters. P95 is the time within which 95% of calls finished. Recall counts matches with both boundaries correct. Exact F1 balances recall with precision. The 0.2 rows identify the builds we measured before release. Startup, browser performance and restoration are excluded.

[Sort the speed results](https://sanketpatel32.github.io/veilspan/benchmarks/?sample=short) · [Check the method and download data](https://github.com/sanketpatel32/veilspan/tree/v0.2.0/benchmarks#short-message-speed)

## What can it miss?

Even the best-scoring mode can leave identifying text visible. In the [earlier retest on 15,752 development documents](https://sanketpatel32.github.io/veilspan/benchmarks/?sample=retest), High Recall left 14.92% of labeled characters visible and masked 7.51% of other characters. That study predates [later age improvements](https://github.com/sanketpatel32/veilspan/blob/v0.2.0/benchmarks/age-review.md). Test representative examples from your own workflow. Reversible masking does not guarantee anonymity or compliance.

## Upgrading and getting help

- [Changes since 0.1.0](https://github.com/sanketpatel32/veilspan/blob/v0.2.0/CHANGELOG.md) cover the new Python backend, additional detections and automatic setup. Existing `Redact()` calls still use Desert Ant.
- [Setup and troubleshooting](https://sanketpatel32.github.io/veilspan/guide/#guide) covers missing dependencies, downloads, label filters and unexpected matches. [Report issues](https://github.com/sanketpatel32/veilspan/issues) with fictional examples only.
- [API and configuration](https://github.com/sanketpatel32/veilspan/blob/v0.2.0/index.md) lists arguments, result fields, offsets, placeholders and detector behavior. [llms.txt](https://sanketpatel32.github.io/veilspan/llms.txt) links to the same documentation for coding assistants.

## License and attribution

Veilspan is independent and licensed under [Apache 2.0](https://github.com/sanketpatel32/veilspan/blob/v0.2.0/LICENSE). The Python rules work on their own. Optional components have separate licenses and are obtained from their publishers. See [NOTICE](https://github.com/sanketpatel32/veilspan/blob/v0.2.0/NOTICE).

The default model integration is powered by [Desert Ant Labs](https://desertant.com). Their [license](https://license.desertant.com/), [terms](https://license.desertant.com/terms) and [attribution requirements](https://license.desertant.com/attribution) apply when using their software. The single-user CLI performs license checks. Review the publisher’s key and deployment requirements before production use. Keep this CLI integration out of multi-user servers.

## Development

From a checkout, run `uv run python -m pytest` for offline tests. Set `VEILSPAN_LIVE=1` for CLI tests. Install the English dependencies and model and set `VEILSPAN_HIGH_RECALL=1` for the additional integration tests. The [benchmark suite](https://github.com/sanketpatel32/veilspan/tree/v0.2.0/benchmarks) uses a separate environment.
