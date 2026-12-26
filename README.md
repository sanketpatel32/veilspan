# Veilspan

[Interactive benchmarks](https://sanketpatel32.github.io/veilspan/#benchmarks) · [PyPI package](https://pypi.org/project/veilspan/) · [Quickstart](https://sanketpatel32.github.io/veilspan/#install)

**0.1.0 is the current release.** The [0.2.0 preview report](benchmarks/README.md) compares an unreleased build with 0.1.0, Microsoft Presidio and scrubadub on 3,000 synthetic documents. The examples below use the stable package.

Mask personal information locally, send only the text you've reviewed, and restore placeholders in a reply. Veilspan is an independent Python wrapper powered by [Desert Ant Labs](https://desertant.com). It uses the official CLI for detection and keeps the mapping in your Python process.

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

Across 1,000 synthetic English documents, Veilspan had the highest exact-span F1 of the three configurations tested. Presidio covered more annotated values. For example, on Gretel, Veilspan fully masked all 110 annotated emails but **none of 271 medical record numbers**. The datasets include categories beyond the model's scope.

| Test set | Detector | Exact F1 | Fully masked | Median time |
| --- | --- | ---: | ---: | ---: |
| Gretel | Veilspan | 50.3% | 38.8% | 13.44 ms |
| | Presidio + spaCy small | 46.2% | 64.7% | 9.37 ms |
| | scrubadub | 22.0% | 13.0% | 0.21 ms |
| Nemotron | Veilspan | 55.6% | 44.0% | 20.33 ms |
| | Presidio + spaCy small | 52.2% | 66.3% | 18.64 ms |
| | scrubadub | 17.4% | 12.3% | 0.45 ms |

[Full results, dataset credits and reproduction steps](https://github.com/sanketpatel32/veilspan/tree/v0.1.0/benchmarks) include precision, recall, p95 latency and per-category coverage. These are sample results from one machine. Review output before sharing anything sensitive.

## License and privacy

- [Apache-2.0](https://github.com/sanketpatel32/veilspan/blob/v0.1.0/LICENSE) covers the independent wrapper. The official CLI, SDK, kernels and weights are obtained separately from the publisher. We ship none of them. This project is unaffiliated with Desert Ant Labs.
- [Desert Ant's license](https://license.desertant.com/) and [terms](https://license.desertant.com/terms) govern use of their software and models. Keep their notices and license checks intact. Credit [Desert Ant Labs](https://desertant.com) in a discoverable place in your product, following their [attribution guide](https://license.desertant.com/attribution).
- Development and evaluation within the terms need no key. Production requires your own account's API key (configure the CLI via `DAL_API_KEY`) or an applicable offline license. Do not ask end users for their keys. Check current usage limits, commercial terms and offline requirements with the publisher.
- This integration uses single-user CLI mode. Do not expose it as a multi-user server. Server deployments have separate SDK and device identification requirements.
- Inference is local. The official license check sends licensing metadata. Keep `original_text`, `items`, `to_dict()` and restored replies private. A reply can repeat or invent placeholders, so only restore into trusted destinations.

## Development

Run `uv run python -m pytest` for the offline suite. Set `VEILSPAN_LIVE=1` to include the official CLI test. The [benchmark guide](https://github.com/sanketpatel32/veilspan/tree/v0.1.0/benchmarks) uses an isolated Python 3.12 environment.
