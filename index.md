# Veilspan 0.2.0 Python reference

[Quickstart](https://sanketpatel32.github.io/veilspan/guide/) · [PyPI](https://pypi.org/project/veilspan/0.2.0/) · [Examples](https://github.com/sanketpatel32/veilspan/tree/main/examples) · [Upgrade notes](https://github.com/sanketpatel32/veilspan/blob/v0.2.0/CHANGELOG.md) · [Playground](https://sanketpatel32.github.io/veilspan/)

Veilspan masks detected personal data in strings. A result holds both the redacted message and the private mapping you need to restore a reply. Review every message before sharing it. A successful call can still miss a name, account number or part of a value.

## Install

Use Python 3.10 or later. This command pins the version covered here.

```sh
python -m pip install "veilspan==0.2.0"
python -m veilspan setup --backend python
```

## Mask and restore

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

Only the first line is a candidate for sharing. Your application supplies the draft. Veilspan never calls an AI service to write it. A draft can insert known placeholders, so check it before restoring. Keep both originals and restored text within the intended trust boundary.

## Functions and clients

Import the public API from `veilspan`.

| Call | Behavior |
| --- | --- |
| `redact_structured(text, options=None)` | Return a `RedactionResult` with local rules. Works offline. Passing `high_recall=True` requires a client instead. |
| `Redact(backend="desertant", executable=None, timeout=120, default_options=None)` | Construct a client. All arguments are keyword-only. Use a `with` block or call `close()` when finished. |
| `Redact(backend="python")` | Use the same rules as the standalone function. The optional English analyzer can be added without Desert Ant. |
| `Redact.from_pretrained()` | Compatibility entry point for the official Desert Ant Redact model only. |
| `client.redaction(text, options=None)` | Mask a single string. Per-call options replace the client defaults for that call. |
| `client.redact_many(texts, options=None)` | Accept an iterable of strings and return a list in order. A single string is invalid. Pass chunks to bound memory. |

Each client serializes requests. Reuse it to avoid starting the model repeatedly. A batch processes exact duplicates once per call. Each result has a separate item list. No cross-document identifier is produced. The [CSV example](https://github.com/sanketpatel32/veilspan/blob/main/examples/batch_csv.py) accepts `--balanced` to reuse one model across all chunks in a file. It defaults to Structured rules.

For standalone fields, the example skips the model only if a single rule already covers the entire input. It sends partial matches and prose intact to Balanced. Use `client.redact_many` directly for ordinary messages to avoid an extra rules pass. See the [batch measurements](https://github.com/sanketpatel32/veilspan/tree/main/benchmarks#balanced-batches).

```python
from veilspan import Redact

tickets = ["Email ana@example.org.", "Email lee@example.org."]
with Redact(backend="python") as client:
    results = client.redact_many(tickets)

for result in results:
    print(result.redacted_text)
    assert result.restore(result.redacted_text) == result.original_text
```

```text
Email [EMAIL_1].
Email [EMAIL_1].
```

The same token refers to a different person in each message. Store the right result with the right conversation. Never use a shared token-to-address table across tickets.

## RedactionOptions

| Argument | Default | Effect |
| --- | --- | --- |
| `labels` | `None` | Select the enabled labels. An explicit empty set masks nothing. High Recall includes organizations by default. |
| `profile` | `"general"` | Add specialized labeled fields with `"healthcare"` or `"finance"`. |
| `consistent_placeholders` | `True` | Reuse a placeholder for identical values of the same label within one document. Set to `False` for separate occurrences. |
| `include_age_statistics` | `False` | Include labeled group means, averages and medians in `AGE`. An explicit label filter must include `Label.AGE`. |
| `minimum_confidence` | `0.6` | Threshold between 0 and 1 for the CLI model. Rules and Presidio use their own detection logic. |
| `high_recall` | `False` | Add the English analyzer to either client backend. Requires the extra and an English model. |

### Choose labels

```python
from veilspan import Label, RedactionOptions, redact_structured

options = RedactionOptions(labels=frozenset({Label.EMAIL}))
event = "Contact ana@example.org from 192.0.2.42"
print(redact_structured(event, options).redacted_text)
```

```text
Contact [EMAIL_1] from 192.0.2.42
```

The IP address was deliberately left visible. Filtering takes place before overlapping spans are merged. Another selected span can still cover an excluded value. `Label.ORG` requires High Recall. Inspect `Label`, `DEFAULT_LABELS` and `ALL_LABELS` for the [complete list](https://github.com/sanketpatel32/veilspan/blob/v0.2.0/src/veilspan/models.py). Use `Label.from_str("ip address")` for strings from configuration.

### Profiles and formats

- General recognizes selected email, international phone, IPv4 and IPv6, date, time and street address formats, labeled names and usernames, US SSNs, checksummed cards and IBANs. It also checks certain employee, customer and medical record IDs and labeled Indian fields such as PAN, GSTIN, IFSC and UPI. Matching a format does not validate identity.
- Healthcare adds fields such as patient, claim, member, encounter and provider identifiers. [Try the intake example](https://sanketpatel32.github.io/veilspan/#intake).
- Finance adds labeled bank accounts, routing numbers, SWIFT/BIC codes, payment references, verification codes and some tax fields. [See a payment example](https://sanketpatel32.github.io/veilspan/guide/#finance).
- Log checks cover selected headers, assignments, token prefixes, credentialed database URLs and complete private key blocks. Labels include `API_KEY`, `AUTH_TOKEN`, `PASSWORD`, `DATABASE_URI` and `PRIVATE_KEY`. Truncated or unfamiliar formats can remain visible. Use a dedicated secret scanner.

### Age and date rules

The rules look for English cues such as “aged 42”, “six months old”, “35 y/o”, “ages 8–12” and “turned 30”. They can use age columns in simple text tables and survey answers on the next line. Units usually remain visible. Years normally range from 0 to 125. Compact forms such as “34F” need a patient cue or a clinical context in the healthcare profile.

Balanced and High Recall can also use a model-recognized given name and surname as context for a following age. Structured needs a separate cue in that situation. Use `Label.DATE` for birthdays. The same label also includes ordinary dates. A cue such as “DOB” can enable a two-digit year, partial date or compact date. Group statistics are opt-in.

```python
from veilspan import RedactionOptions, redact_structured

options = RedactionOptions(include_age_statistics=True)
text = "Age: 34. Mean age: 34. Payment: 34%."
print(redact_structured(text, options).redacted_text)
```

```text
Age: [AGE_1]. Mean age: [AGE_1]. Payment: 34%.
```

## Results, counts and offsets

- `result.redacted_text` contains the masked string. `result.original_text` retains the input. `result.items` lists one `RedactionItem` per replacement in order. `len(result)` counts replacements and `bool(result)` tells you whether there were any.
- `item.label`, `placeholder`, `confidence`, `source`, `original`, `start` and `end` describe the match. `item.span` is the pair of Python character offsets, with an exclusive end. `text[item.start:item.end]` equals `item.original`. Convert offsets before using byte indices or JavaScript UTF-16 positions.
- `source` is `rule`, `cli`, `presidio` or `combined`. A rule score of 1.0 indicates a pattern match. Scores are not calibrated probabilities.
- `result.summary()` reports `detections`, `characters_masked`, `by_label` and `by_source` without the original values. Both result and item `to_dict()` methods include private values.
- `result.restore(llm_reply)` replaces exact known tokens once. Unknown tokens stay unchanged. Literal tokens already in the input are reserved when numbering new tokens.
- Overlapping selected spans form one replacement. The leftmost label wins. For the same start, longer spans take priority, then rules, CLI and Presidio. A crossing overlap uses the lower score and source `combined`. Adjacent values remain separate.

## Model setup and troubleshooting

Balanced uses the official Desert Ant model plus rules. High Recall also runs English analysis. Install the extra for either English analyzer configuration. Pick the setup command that matches the client you will use.

| Client | Preparation |
| --- | --- |
| Structured | `python -m veilspan setup --backend python` |
| Balanced | `python -m veilspan setup` |
| High Recall | `python -m pip install "veilspan[high-recall]==0.2.0"` then `python -m veilspan setup --high-recall` |
| Python rules with Presidio only | Install the same extra, then `python -m veilspan setup --backend python --high-recall` |

[Copy the corresponding client examples](https://sanketpatel32.github.io/veilspan/guide/#modes). The English option without Desert Ant is a separate configuration. Its performance cannot be inferred from the full High Recall measurements.

- `Redact()` checks `executable=`, then `VEILSPAN_CLI`, then `desertant` on PATH. On supported hosts it can fetch a pinned [CLI 1.4.0](https://github.com/Desert-Ant-Labs/desert-ant-cli/releases/tag/v1.4.0). Automatic setup supports Windows x64, Apple Silicon and Linux x64 or ARM64 with glibc 2.35+ and libcurl. See [platform requirements](https://github.com/Desert-Ant-Labs/desert-ant-cli#install).
- The English analyzer reuses an installed `en_core_web_sm` or obtains [3.8.0 model data](https://github.com/explosion/spacy-models/releases/tag/en_core_web_sm-3.8.0). We tested the optional stack with Python 3.12.
- Use `VEILSPAN_CACHE_DIR` for a private cache. Veilspan verifies pinned SHA-256 hashes before unpacking downloads. `VEILSPAN_AUTO_DOWNLOAD=0` disables its downloads. The official CLI handles its own model cache and license checks separately.
- A missing detector raises an error. Check the selected interpreter with `python -m pip show veilspan`, prepare the runtime before serving work, and check the CLI path. The positive `timeout` is in seconds for CLI calls. Recreate a client after a timeout. Stop on detection failures and keep the original private.

## Evaluation

The [full comparison](https://sanketpatel32.github.io/veilspan/benchmarks/) and [short-message test](https://sanketpatel32.github.io/veilspan/benchmarks/?sample=short) use the 0.2.0 PyPI wheel. All six configurations return masked text inside the timer. Accuracy uses detector positions. The [age review](https://sanketpatel32.github.io/veilspan/benchmarks/#ages) covers separate records. Development and evaluation data overlap, so check your own workload.

## License and deployment

The Python library and its rules use [Apache 2.0](https://github.com/sanketpatel32/veilspan/blob/v0.2.0/LICENSE). See [NOTICE](https://github.com/sanketpatel32/veilspan/blob/v0.2.0/NOTICE) for optional components. The default model integration is powered by [Desert Ant Labs](https://desertant.com). Their [terms](https://license.desertant.com/terms) and [attribution rules](https://license.desertant.com/attribution) apply. For production, use your own account’s key as directed by the publisher. The single-user CLI integration is unsuitable for a multi-user service. Consult the publisher for server or disconnected deployments.
