# Age detection in Veilspan 0.3.0

[Try the example](https://sanketpatel32.github.io/veilspan/benchmarks/#ages) · [Results CSV](age-review-v0.3.0.csv) · [Counts and selection](age-review-v0.3.0.json) · [Full comparison](README.md#leaderboard)

Balanced fully masked **468 of 491** labeled ages with the published [0.3.0 wheel](https://pypi.org/project/veilspan/0.3.0/). With `include_age_statistics=True`, it masked 474. We ran both options on every one of the same 5,000 English Nemotron documents. This is a regression check on data used while tuning the rules, separate from the main six-dataset study.

## Release results

| Mode and settings | Fully hidden | Missed | Exact AGE | AGE predictions | AGE precision | AGE recall | AGE F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Balanced · default | 468 | 23 | 460 | 548 | 83.94% | 93.69% | 88.55% |
| Balanced · group averages | 474 | 17 | 466 | 554 | 84.12% | 94.91% | 89.19% |
| Structured · default | 466 | 25 | 458 | 546 | 83.88% | 93.28% | 88.33% |
| Structured · group averages | 472 | 19 | 464 | 552 | 84.06% | 94.50% | 88.97% |

The [0.2.0 results](age-review-v0.2.0.csv) cover the same rows.

We checked the row-selection digest against the original age review. The [runner](age_check.py) verifies restoration and records aggregate counts only. A fully hidden value can sit inside a longer mask. An exact AGE match also requires the right label and boundaries.

## Earlier development builds

| Mode and build | Fully hidden | Missed | Exact AGE | AGE predictions | AGE precision | AGE recall | AGE F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Balanced before | 440 | 51 | 432 | 520 | 83.08% | 87.98% | 85.46% |
| Balanced updated | 468 | 23 | 460 | 548 | 83.94% | 93.69% | 88.55% |
| Structured before | 440 | 51 | 432 | 523 | 82.60% | 87.98% | 85.21% |
| Structured updated | 466 | 25 | 458 | 549 | 83.42% | 93.28% | 88.08% |

Fully hidden means that no character in the annotated age remained visible. A longer span or a different label can do that. An exact AGE match must also have the correct label and character boundaries. Precision is the share of AGE predictions that matched exactly. Recall is the share of labeled ages matched exactly. Some unmatched predictions may be valid ages missing from the reference.

## What happened to the 51 misses?

The 51 original misses occurred in 44 documents. All 28 additional Balanced matches had the correct label and boundaries. Previously hidden ages stayed hidden. Unmatched AGE predictions stayed at 88. The rules handle survey answers, age brackets, descriptions in prose and a blank line after a table header. Balanced and High Recall also use a recognized first name and surname to interpret a following age. That context recovered two ages missed by Structured.

| Manual review | Labels | Outcome |
| --- | ---: | --- |
| Personal ages and age groups | 28 | Matched by the updated Balanced build |
| Explicit group averages | 6 | Matched in a later opt-in check |
| Durations and payment terms | 7 | Left outside the AGE label |
| Money | 3 | Left outside the AGE label |
| Percentages | 3 | Left outside the AGE label |
| Measurements, size and a sports count | 3 | Left outside the AGE label |
| Ambiguous inspection note | 1 | Needs human context |

The manual review did not change the source annotations. All 23 remaining misses still count in the table. We excluded the incomplete 10,000-document comparison.

## Including group statistics

Personal ages are enabled by default in 0.3.0. Set `include_age_statistics=True` to include explicitly labeled averages, means and medians. An explicit label filter must allow `Label.AGE`.

```python
from veilspan import RedactionOptions, redact_structured

text = "Age: 34. Mean age: 34. Payment: 34%."
options = RedactionOptions(include_age_statistics=True)
result = redact_structured(text, options)
assert result.redacted_text == "Age: [AGE_1]. Mean age: [AGE_1]. Payment: 34%."
assert result.restore(result.redacted_text) == text
```

The same options can be passed to `client.redaction(text, options)`. Repeated values with the same label use one placeholder by default. An independent model may still flag numbers under other labels. PyPI v0.1.0 does not support the option or `redact_structured`.

Before publication we checked the 23 outstanding annotations in 18 documents with local rules and saved CLI detections. All six group averages matched exactly, five in a single document. No other masks were added. This targeted replay used saved detections. The release rows above include fresh inference across the entire sample.

## Scope and selection

The [Nemotron PII](https://huggingface.co/datasets/nvidia/Nemotron-PII) source revision, row-selection digest and build hashes are in the [JSON](age-review-v0.3.0.json). We used the existing [benchmark loader](corpus.py) UID ordering after excluding the first 1,000 source records. The selected positions were 7,000 through 11,999 in zero-based hash order. Previously used texts and duplicates were excluded. Detection results did not determine which documents were selected.

The before build is the one used in the [preview retest](README.md#preview-retest). The after build includes the personal-age fixes. The statistics option was checked in a third build. Every scored output was checked for valid character offsets and exact restoration. High Recall was checked on the 44 affected documents and has no updated full-sample score here.
