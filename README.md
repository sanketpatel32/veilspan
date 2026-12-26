# Veilspan

[Try your own text](https://sanketpatel32.github.io/veilspan/try/) · [Interactive leaderboard](https://sanketpatel32.github.io/veilspan/#benchmarks) · [Age check](https://sanketpatel32.github.io/veilspan/#ages) · [Mode guide](https://sanketpatel32.github.io/veilspan/#modes) · [PyPI package](https://pypi.org/project/veilspan/) · [Quickstart](https://sanketpatel32.github.io/veilspan/#install) · [llms.txt](https://sanketpatel32.github.io/veilspan/llms.txt)

Mask personal information locally, send only the text you've reviewed, and restore placeholders in a reply. Veilspan is an independent Python wrapper powered by [Desert Ant Labs](https://desertant.com). The released package uses the official CLI for detection and keeps the mapping in your Python process.

**0.1.0 is the current release.** The installation and Python examples below use that version. If you need to run without a CLI, see the [Python-only option in the unreleased v0.2.0 preview](https://sanketpatel32.github.io/veilspan/#python-only).

## Try it in your browser

Edit a fictional [support ticket](https://sanketpatel32.github.io/veilspan/try/#support), [bug report](https://sanketpatel32.github.io/veilspan/try/#bug), [intake form](https://sanketpatel32.github.io/veilspan/try/#intake) or [meeting note](https://sanketpatel32.github.io/veilspan/try/#notes). Choose **Try a reply**, edit the draft and restore the placeholders locally.

The [playground](try/README.md) runs the v0.2.0 preview’s Structured rules in a browser worker. It downloads the runtime and needs no installation. The playground never uploads the message. Use fictional data and review every result. Rules can leave free-form names visible.

## Install

1. Install the [official Desert Ant CLI](https://github.com/Desert-Ant-Labs/desert-ant-cli#install) from its publisher and check `desertant --version`. Tested with [v1.4.0](https://github.com/Desert-Ant-Labs/desert-ant-cli/releases/tag/v1.4.0). If the executable is outside your PATH, set `VEILSPAN_CLI` to its absolute path.
2. With Python 3.10 or later, run `python -m pip install veilspan`. The Python package has no third-party Python runtime dependencies.

On first use the CLI downloads and caches its own [Redact model](https://huggingface.co/desert-ant-labs/redact). Allow network access for downloads and license checks. Read the [license requirements](#license-and-privacy) before use.

## Mask and restore

```python
from veilspan import Redact

with Redact.from_pretrained() as client:
    result = client.redaction("Email Anna at anna@example.org.")
    print(result.redacted_text)  # Email [GIVEN_NAME_1] at [EMAIL_1].
    assert result.restore(result.redacted_text) == result.original_text
    print(result.restore("Sent to [EMAIL_1]."))  # Sent to anna@example.org.
```

Reuse the same client for multiple documents. It keeps one local CLI process running and serializes concurrent requests. Input goes through a pipe, outside the command line. Each item has a label, confidence, placeholder, original value and Python character offsets. `text[item.start:item.end]` is the original value.

```python
from veilspan import Label, Redact, RedactionOptions

options = RedactionOptions(labels=frozenset({Label.EMAIL, Label.PHONE}))
with Redact(default_options=options) as client:
    result = client.redaction("Email Anna at anna@example.org.")
    print(result.redacted_text)  # Email Anna at [EMAIL_1].
```

Filtering leaves other categories visible. The CLI applies a default neural confidence threshold of 0.6 and handles structured values separately. Organization masking is unavailable through this CLI. Identical values of the same type share a placeholder within a document unless you set `consistent_placeholders=False`.

## How often does it miss sensitive information?

We compared the [three released configurations](https://sanketpatel32.github.io/veilspan/?sample=expanded&released=1#benchmarks) across 81,100 labeled values. Exact F1 rewards correct boundaries. Document miss rate counts documents with any labeled character left visible, among documents with at least one target value.

| Released tool | Exact F1 | Precision | Recall | Doc miss rate | Docs/s |
| --- | ---: | ---: | ---: | ---: | ---: |
| Veilspan 0.1.0 | **42.64%** | 50.50% | 36.89% | 96.03% | 19.6 |
| Presidio + spaCy small | 41.85% | 36.48% | **49.07%** | **85.43%** | 25.8 |
| scrubadub | 18.82% | **68.28%** | 10.91% | 99.59% | **1,235.9** |

These measurements reflect a specific mix of documents and three warm runs on one Windows PC. Check the [results by dataset](benchmarks/README.md#results-by-dataset) or [download the CSV](benchmarks/results-expanded-v0.2.0.csv). Review every output before sharing it. The [original v0.1.0 report](https://github.com/sanketpatel32/veilspan/tree/v0.1.0/benchmarks) remains available.

## Preview results

The v0.2.0 preview adds `Redact(backend="python")` for batches and `redact_structured(text)` for one message. Both run the Structured rules without a CLI, model download or network connection. Rules can miss names and places in prose. The Python client can also use the optional English analyzer without Desert Ant. That combination needs a separate English model and has no benchmark score yet.

Balanced combines the model with Python rules and is the preview default. Structured runs without a model. High Recall adds an English analyzer for cases where a reviewer can check extra masks. These are settings of one SDK. [Compare the modes and their speeds](https://sanketpatel32.github.io/veilspan/#modes).

- In the [six-dataset retest](benchmarks/README.md#preview-retest), Balanced reached **59.74% exact F1** on 15,752 documents. These records informed development. About 30% of labeled characters remained visible in Balanced output.
- In a [separate age review](benchmarks/age-review.md), Balanced hid 468 of 491 labeled ages after we revised the rules. Misses fell from 51 to 23 on those same 5,000 documents. The [interactive example](https://sanketpatel32.github.io/veilspan/#ages) shows when group averages stay visible.

The preview option `RedactionOptions(include_age_statistics=True)` masks explicitly labeled averages and medians. A targeted check caught six group averages across two documents. That follow-up is separate from both benchmark scores.

## License and privacy

- [Apache-2.0](https://github.com/sanketpatel32/veilspan/blob/v0.1.0/LICENSE) covers the independent wrapper. The official CLI, SDK, kernels and weights are obtained separately from the publisher. We ship none of them. This project is unaffiliated with Desert Ant Labs.
- [Desert Ant's license](https://license.desertant.com/) and [terms](https://license.desertant.com/terms) govern use of their software and models. Keep their notices and license checks intact. Credit [Desert Ant Labs](https://desertant.com) in a discoverable place in your product, following their [attribution guide](https://license.desertant.com/attribution).
- Development and evaluation within the terms need no key. Production requires your own account's API key (configure the CLI via `DAL_API_KEY`) or an applicable offline license. Do not ask end users for their keys. Check current usage limits, commercial terms and offline requirements with the publisher.
- This integration uses single-user CLI mode. Do not expose it as a multi-user server. Server deployments have separate SDK and device identification requirements.
- Inference is local. The official license check sends licensing metadata. Keep `original_text`, `items`, `to_dict()` and restored replies private. A reply can repeat or invent placeholders, so only restore into trusted destinations.

## Development

Run `uv run python -m pytest` for the offline suite. Set `VEILSPAN_LIVE=1` to include the official CLI test. The [benchmark guide](https://github.com/sanketpatel32/veilspan/tree/v0.1.0/benchmarks) uses an isolated Python 3.12 environment.
