# Veilspan

Veilspan replaces personal details with placeholders. You can share a reviewed message, then restore those details privately in a reply.

```text
Original   Email maya@example.org about the damaged order.
Redacted   Email [EMAIL_1] about the damaged order.
Reply      We’ll send the return label to [EMAIL_1].
Restored   We’ll send the return label to maya@example.org.
```

[**Try the playground**](https://sanketpatel32.github.io/veilspan/) · [Python guide](https://sanketpatel32.github.io/veilspan/guide/) · [Benchmarks](https://sanketpatel32.github.io/veilspan/benchmarks/)

## Try it in your browser

No installation needed. Edit a [support ticket](https://sanketpatel32.github.io/veilspan/#support), [bug report](https://sanketpatel32.github.io/veilspan/#bug), [intake form](https://sanketpatel32.github.io/veilspan/#intake) or [meeting note](https://sanketpatel32.github.io/veilspan/#notes). Select **Copy result** to copy the redacted message. To put details back, select **Restore a reply**, edit the draft and select **Restore details**.

The [playground](try/README.md) uses rules from the v0.2.0 preview. Your message stays in the browser. Use fictional data and check for missed names and other details before sharing.

## How fast is redaction?

We timed the complete Python call from a message to masked text. On **120 short messages**, the Structured preview was fastest. Among released tools, scrubadub was fastest and Microsoft Presidio found the most labeled values.

| Tool | Messages/s | Median | P95 | Recall | Exact F1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Veilspan Structured (preview) | **7,533.5** | **0.107 ms** | **0.344 ms** | 50.81% | 59.35% |
| scrubadub 2.0.1 | 3,068.1 | 0.189 ms | 1.441 ms | 10.90% | 18.91% |
| Microsoft Presidio + spaCy small | 114.4 | 8.122 ms | 20.648 ms | 48.49% | 38.60% |
| Veilspan Balanced (preview) | 70.5 | 12.337 ms | 23.294 ms | 62.65% | **59.73%** |
| Veilspan 0.1.0 | 60.8 | 13.867 ms | 30.478 ms | 31.55% | 34.92% |
| Veilspan High Recall (preview) | 52.2 | 18.283 ms | 37.298 ms | **71.93%** | 53.73% |

These are three warm passes on one Windows PC. Messages averaged 275 characters. P95 is the time 95% of calls finished within. Recall measures exact matches across 431 labels. High Recall found 310, compared with Structured’s 219. Browser and startup times can differ.

[Sort the speed results](https://sanketpatel32.github.io/veilspan/benchmarks/?sample=short) · [Released tools only](https://sanketpatel32.github.io/veilspan/benchmarks/?sample=short&released=1) · [Test method and downloads](benchmarks/README.md#short-message-speed)

## Install

[PyPI v0.1.0](https://pypi.org/project/veilspan/) is the current release. It uses the official Desert Ant CLI. The browser preview has a different API.

1. Install the [Desert Ant CLI](https://github.com/Desert-Ant-Labs/desert-ant-cli#install) and check it with `desertant --version`. Tested with [CLI 1.4.0](https://github.com/Desert-Ant-Labs/desert-ant-cli/releases/tag/v1.4.0). If needed, set `VEILSPAN_CLI` to the absolute path of the executable.
2. Install Veilspan with Python 3.10 or later.

```sh
python -m pip install veilspan
```

The CLI downloads its [model](https://huggingface.co/desert-ant-labs/redact) on first use. Review the [license and privacy notes](#license-and-privacy).

## Mask and restore

```python
from veilspan import Redact

with Redact() as client:
    result = client.redaction("Email Anna at anna@example.org.")
    print(result.redacted_text)  # Email [GIVEN_NAME_1] at [EMAIL_1].
    assert result.restore(result.redacted_text) == result.original_text
    print(result.restore("Sent to [EMAIL_1]."))  # Sent to anna@example.org.
```

<details>
<summary>Filter fields and reuse a client</summary>

Reuse the same client for multiple documents. It keeps one local CLI process running and serializes concurrent requests. Input goes through a pipe, outside the command line. Each item has a label, confidence, placeholder, original value and Python character offsets. `text[item.start:item.end]` is the original value.

```python
from veilspan import Label, Redact, RedactionOptions

options = RedactionOptions(labels=frozenset({Label.EMAIL, Label.PHONE}))
with Redact(default_options=options) as client:
    result = client.redaction("Email Anna at anna@example.org.")
    print(result.redacted_text)  # Email Anna at [EMAIL_1].
```

Filtering leaves other categories visible. The CLI applies a default neural confidence threshold of 0.6 and handles structured values separately. Organization masking is unavailable through this CLI. Identical values of the same type share a placeholder within a document unless you set `consistent_placeholders=False`.

</details>

## How often does it miss sensitive information?

In our six-dataset study, Veilspan v0.1.0 had the highest exact F1 of the three released tools (42.64%). It still left at least one labeled character visible in 96.03% of documents with sensitive labels. That measure counts even a single space. Use the [interactive ranking](https://sanketpatel32.github.io/veilspan/benchmarks/?sample=expanded&released=1&sort=f1) to compare released tools on your workload.

<details>
<summary>See the released tools side by side</summary>

| Released tool | Exact F1 | Precision | Recall | Doc miss rate | Docs/s |
| --- | ---: | ---: | ---: | ---: | ---: |
| Veilspan 0.1.0 | **42.64%** | 50.50% | 36.89% | 96.03% | 19.6 |
| Presidio + spaCy small | 41.85% | 36.48% | **49.07%** | **85.43%** | 25.8 |
| scrubadub | 18.82% | **68.28%** | 10.91% | 99.59% | **1,235.9** |

This older study included longer inputs. Presidio and scrubadub returned detection positions only. Use the [short-message comparison](#how-fast-is-redaction) above for complete masking times. Check the [results by dataset](benchmarks/README.md#results-by-dataset) or [download the CSV](benchmarks/results-expanded-v0.2.0.csv). Review every output before sharing it. The [original v0.1.0 report](https://github.com/sanketpatel32/veilspan/tree/v0.1.0/benchmarks) remains available.

</details>

## Preview results

The playground uses Structured rules. Balanced combines the rules with a model and High Recall adds an English analyzer. These are three settings of one preview, unavailable on PyPI. [Compare modes and speeds](https://sanketpatel32.github.io/veilspan/benchmarks/#modes) or read about [running without a CLI](https://sanketpatel32.github.io/veilspan/guide/#python-only).

Balanced scored **59.74% exact F1** on [15,752 development documents](benchmarks/README.md#preview-retest). About 30% of labeled characters stayed visible. A [separate review](benchmarks/age-review.md) found that the updated Balanced rules hid 468 of 491 labeled ages. [Explore the age example](https://sanketpatel32.github.io/veilspan/benchmarks/#ages).

## License and privacy

The released Python package is an independent wrapper powered by [Desert Ant Labs](https://desertant.com).

- [Apache-2.0](https://github.com/sanketpatel32/veilspan/blob/v0.1.0/LICENSE) covers the independent wrapper. The official CLI, SDK, kernels and weights are obtained separately from the publisher. We ship none of them. This project is unaffiliated with Desert Ant Labs.
- [Desert Ant's license](https://license.desertant.com/) and [terms](https://license.desertant.com/terms) govern use of their software and models. Keep their notices and license checks intact. Credit [Desert Ant Labs](https://desertant.com) in a discoverable place in your product, following their [attribution guide](https://license.desertant.com/attribution).
- Development and evaluation within the terms need no key. Production requires your own account's API key (configure the CLI via `DAL_API_KEY`) or an applicable offline license. Do not ask end users for their keys. Check current usage limits, commercial terms and offline requirements with the publisher.
- This integration uses single-user CLI mode. Do not expose it as a multi-user server. Server deployments have separate SDK and device identification requirements.
- Inference is local. The official license check sends licensing metadata. Keep `original_text`, `items`, `to_dict()` and restored replies private. A reply can repeat or invent placeholders, so only restore into trusted destinations.

## Development

See the [assistant guide](https://sanketpatel32.github.io/veilspan/llms.txt) for version-specific API details. Run `uv run python -m pytest` for the offline suite. Set `VEILSPAN_LIVE=1` to include the official CLI test. The [benchmark guide](https://github.com/sanketpatel32/veilspan/tree/v0.1.0/benchmarks) uses an isolated Python 3.12 environment.
