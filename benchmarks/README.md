# Redaction benchmarks

[Interactive comparison](https://sanketpatel32.github.io/veilspan/#benchmarks) · [All measurements](results-v0.2.0.json) · [Original v0.1.0 report](https://github.com/sanketpatel32/veilspan/tree/v0.1.0/benchmarks)

We compared six configurations on 3,000 synthetic English documents. The 0.2.0 measurements describe a local release candidate. [PyPI](https://pypi.org/project/veilspan/) lists available releases.

## Leaderboard

Ranked by exact-match F1 across 2,000 held-out documents with 12,777 labeled values. **Bold** marks the best observed result in each column. Higher is better except for document miss rate and memory use.

| Rank | Configuration | Exact F1 | Precision | Recall | Doc miss rate | Docs/s | Memory (MiB) |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | Veilspan Balanced (preview) | **71.34%** | 83.98% | 62.00% | 80.50% | 48.5 | 81.4 |
| 2 | Veilspan High recall (preview) | 61.32% | 58.57% | **64.35%** | **59.70%** | 32.1 | 204.5 |
| 3 | Veilspan 0.1.0 | 55.14% | 80.10% | 42.04% | 97.60% | 49.5 | 80.9 |
| 4 | Presidio + spaCy small | 51.74% | 51.22% | 52.27% | 85.55% | 59.6 | 148.6 |
| 5 | Veilspan Structured (preview) | 49.46% | **85.79%** | 34.74% | 95.75% | **3,655.3** | **26.2** |
| 6 | scrubadub | 20.69% | 79.21% | 11.90% | 99.75% | 2,846.8 | 150.1 |

Among the [released configurations](https://sanketpatel32.github.io/veilspan/?released=1#benchmarks), Veilspan 0.1.0 leads on F1 and precision. Presidio has the highest recall and fewest documents with misses. Scrubadub is fastest.

We pool counts from 1,000 Gretel and 1,000 Nemotron documents. A document counts as a miss if any annotated character remains visible, including whitespace. For throughput, we divide the total document count by the combined time of both datasets in each pass, then take the median of three passes. Memory is a separate post-warm-up measurement. See [how we score the results](#reading-the-numbers) and [what the detectors missed](#exact-spans-and-missed-values).

To check this table against the published JSON and the website’s scoring code, run `node --test benchmarks/leaderboard.test.cjs` from the repository root.

## What changed

The candidate’s default mode combines the publisher’s model with local rules. High recall adds Microsoft Presidio. Structured uses standalone Python rules with no language model. We used the general profile throughout this comparison. Healthcare and finance have a [separate check](#industry-profiles).

- **Gretel** — Balanced fully masked 71.4% of values, up from 39.8%. The gain was 31.7 percentage points (paired bootstrap 95% interval 30.4–33.0). High recall covered 85.0% and masked 8.98% of unannotated characters.
- **Nemotron** — Balanced fully masked 60.8% of values, up from 44.9%. The gain was 15.8 percentage points (paired bootstrap 95% interval 14.8–16.9). High recall covered 77.8% and masked 3.74% of unannotated characters.

A high F1 score can hide significant exposure. Even high recall left at least one annotated character exposed in 44.9% of Gretel documents and 74.5% of Nemotron documents. That includes unmasked whitespace and labels outside the detectors’ scope, such as occupations. Check the fields that matter for your application and review the output before sharing it.

## Held-out documents

Each detector saw the same 1,000 new documents per dataset. Percentages include every annotation, except in the direct identifier column. Lower is better for documents with misses, exposed characters and extra masking.

| Dataset | Configuration | Full coverage | Direct identifiers | Docs with misses | Exposed chars | Extra masking |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Gretel | Veilspan 0.1.0 | 39.8% | 40.9% | 96.9% | 55.5% | 0.59% |
| Gretel | 0.2 balanced | 71.4% | 77.0% | 69.6% | 25.3% | 1.71% |
| Gretel | 0.2 high recall | 85.0% | 88.9% | 44.9% | 9.9% | 8.98% |
| Gretel | 0.2 structured | 50.3% | 54.6% | 91.7% | 46.3% | 1.27% |
| Gretel | Presidio | 64.7% | 65.5% | 80.6% | 25.1% | 8.66% |
| Gretel | scrubadub | 14.3% | 17.3% | 99.5% | 82.7% | 0.26% |
| Nemotron | Veilspan 0.1.0 | 44.9% | 75.0% | 98.3% | 45.1% | 0.18% |
| Nemotron | 0.2 balanced | 60.8% | 90.6% | 91.4% | 33.4% | 0.22% |
| Nemotron | 0.2 high recall | 77.8% | 97.9% | 74.5% | 20.5% | 3.74% |
| Nemotron | 0.2 structured | 28.7% | 42.8% | 99.8% | 71.2% | 0.05% |
| Nemotron | Presidio | 66.6% | 79.5% | 90.5% | 28.7% | 3.60% |
| Nemotron | scrubadub | 14.0% | 22.2% | 100.0% | 72.3% | 0.13% |

### Exact spans and missed values

| Dataset | Configuration | Precision | Recall | F1 | Fully covered | Partly covered | Entirely missed |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Gretel | Veilspan 0.1.0 | 74.1% | 38.6% | 50.7% | 1,687 | 267 | 2,288 |
| Gretel | 0.2 balanced | 79.3% | 69.9% | 74.3% | 3,030 | 299 | 913 |
| Gretel | 0.2 high recall | 57.4% | 72.7% | 64.2% | 3,605 | 397 | 240 |
| Gretel | 0.2 structured | 85.4% | 50.0% | 63.1% | 2,135 | 126 | 1,981 |
| Gretel | Presidio | 45.3% | 53.6% | 49.1% | 2,744 | 819 | 679 |
| Gretel | scrubadub | 91.8% | 13.7% | 23.9% | 605 | 26 | 3,611 |
| Nemotron | Veilspan 0.1.0 | 83.1% | 43.7% | 57.3% | 3,836 | 340 | 4,359 |
| Nemotron | 0.2 balanced | 87.0% | 58.1% | 69.7% | 5,186 | 321 | 3,028 |
| Nemotron | 0.2 high recall | 59.3% | 60.2% | 59.7% | 6,639 | 286 | 1,610 |
| Nemotron | 0.2 structured | 86.2% | 27.2% | 41.3% | 2,446 | 200 | 5,889 |
| Nemotron | Presidio | 54.9% | 51.6% | 53.2% | 5,687 | 554 | 2,294 |
| Nemotron | scrubadub | 73.0% | 11.0% | 19.1% | 1,193 | 89 | 7,253 |

### Selected data types

These are counts of fully covered values, including internal whitespace. Very small groups are unstable. Use the interactive comparison for all labels.

| Dataset | Data type | Labeled | 0.1.0 | Balanced | High recall | Structured | Presidio | scrubadub |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Gretel | Email | 229 | 229 | 229 | 229 | 229 | 229 | 229 |
| Gretel | First name | 233 | 216 | 216 | 231 | 0 | 180 | 0 |
| Gretel | Phone number | 187 | 160 | 176 | 187 | 99 | 154 | 66 |
| Gretel | Medical record number | 499 | 2 | 412 | 498 | 410 | 255 | 0 |
| Gretel | Employee ID | 198 | 2 | 85 | 153 | 83 | 100 | 0 |
| Gretel | Customer ID | 195 | 0 | 93 | 119 | 93 | 43 | 0 |
| Gretel | Date of birth | 448 | 4 | 448 | 448 | 448 | 448 | 0 |
| Gretel | Street address | 177 | 1 | 77 | 77 | 75 | 0 | 0 |
| Gretel | Account number | 31 | 29 | 29 | 29 | 0 | 11 | 0 |
| Nemotron | Email | 426 | 426 | 426 | 426 | 426 | 425 | 396 |
| Nemotron | First name | 783 | 718 | 718 | 773 | 0 | 666 | 0 |
| Nemotron | Phone number | 219 | 219 | 219 | 219 | 219 | 219 | 217 |
| Nemotron | Medical record number | 141 | 55 | 127 | 140 | 118 | 106 | 1 |
| Nemotron | Employee ID | 93 | 44 | 85 | 89 | 68 | 42 | 0 |
| Nemotron | Customer ID | 196 | 79 | 176 | 185 | 164 | 128 | 25 |
| Nemotron | Date of birth | 138 | 1 | 138 | 138 | 138 | 138 | 0 |
| Nemotron | Street address | 189 | 6 | 172 | 174 | 164 | 2 | 0 |
| Nemotron | Account number | 207 | 156 | 156 | 191 | 8 | 146 | 7 |
| Nemotron | Occupation | 406 | 3 | 3 | 33 | 0 | 30 | 0 |

### Warm performance

Balanced took about 2 ms longer per document at the median on Gretel and 1 ms longer on Nemotron than version 0.1.0. The speed gains were in the standalone rules and batches with repeats. Structured skips names and other free text, so its throughput comes with substantially less coverage.

| Dataset | Configuration | Median ms | p95 ms | p99 ms | Docs/s | Chars/s |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Gretel | Veilspan 0.1.0 | 12.020 | 20.533 | 27.526 | 75.9 | 16,408 |
| Gretel | 0.2 balanced | 13.969 | 31.601 | 45.582 | 71.9 | 15,544 |
| Gretel | 0.2 high recall | 19.695 | 39.014 | 57.237 | 45.5 | 9,842 |
| Gretel | 0.2 structured | 0.113 | 0.261 | 0.394 | 7,864.4 | 1,699,617 |
| Gretel | Presidio | 10.337 | 24.379 | 34.736 | 98.8 | 21,357 |
| Gretel | scrubadub | 0.225 | 0.535 | 0.810 | 3,840.1 | 829,910 |
| Nemotron | Veilspan 0.1.0 | 24.847 | 69.058 | 109.461 | 37.8 | 35,757 |
| Nemotron | 0.2 balanced | 25.951 | 71.012 | 108.999 | 36.6 | 34,629 |
| Nemotron | 0.2 high recall | 34.031 | 87.860 | 112.593 | 24.6 | 23,295 |
| Nemotron | 0.2 structured | 0.335 | 1.014 | 1.328 | 2,376.8 | 2,248,263 |
| Nemotron | Presidio | 21.976 | 67.947 | 113.296 | 41.6 | 39,378 |
| Nemotron | scrubadub | 0.348 | 0.998 | 1.605 | 2,334.4 | 2,208,149 |

### Startup and control messages

| Configuration | First result, ms | Resident MiB | Clean messages changed out of 100 |
| --- | ---: | ---: | ---: |
| Veilspan 0.1.0 | 78.5 | 80.9 | 24 |
| 0.2 balanced | 91.6 | 81.4 | 24 |
| 0.2 high recall | 1,601.8 | 204.5 | 58 |
| 0.2 structured | 29.8 | 26.2 | 0 |
| Presidio | 1,428.3 | 148.6 | 48 |
| scrubadub | 1,659.7 | 150.1 | 0 |

The control set uses 20 hand-written templates with five numeric substitutions each. This measures unwanted masking in ordinary software messages, not a population-wide false positive rate.

## Repeated records

The [batch experiment](batch-v0.2.0.json) compares the same balanced client processing 100 inputs individually or in one batch. Exact duplicates reuse a result inside that call. We checked identical return values, alternated execution order and used the median of three runs on each workload. The workload uses the first N Gretel records repeated to reach 100.

| Unique inputs | Repeats | Individual calls, ms | Batch, ms | Ratio of individual to batch time |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 0 | 1,279.8 | 1,329.5 | 0.96× |
| 50 | 50 | 1,379.1 | 686.5 | 2.01× |
| 25 | 75 | 1,325.9 | 328.8 | 4.03× |

## Industry profiles

For the [profile comparison](profiles-v0.2.0.json) we selected held-out documents containing the field types below. Both settings ran on the same text. Coverage here counts only those field types. Extra masking uses all unannotated characters in those documents. These synthetic samples do not establish suitability for a medical or financial workflow.

- Healthcare covers medical record and health plan beneficiary numbers in this check.
- Finance covers account and routing numbers, card verification codes, PINs, SWIFT/BIC and tax IDs.

| Dataset | Profile | Documents | Target values | General covered | Profile covered | Extra masking, general → profile |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Gretel | Healthcare | 420 | 505 | 413 | 416 | 1.10% → 1.10% |
| Gretel | Finance | 71 | 89 | 54 | 77 | 2.04% → 2.04% |
| Nemotron | Healthcare | 158 | 233 | 153 | 207 | 0.22% → 0.22% |
| Nemotron | Finance | 309 | 470 | 252 | 397 | 0.22% → 0.23% |

## Original sample rerun

The first 500 documents per dataset are a regression check. Exact F1 now uses the same overlap policy for all detectors. The legacy raw F1 column preserves the previous span-counting convention.

| Dataset | Configuration | Full coverage | F1 | Legacy raw F1 | Extra masking | Median ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Gretel | Veilspan 0.1.0 | 38.8% | 50.3% | 50.3% | 0.66% | 11.666 |
| Gretel | 0.2 balanced | 71.6% | 75.2% | 75.2% | 1.71% | 13.355 |
| Gretel | 0.2 high recall | 86.2% | 63.9% | 63.9% | 8.93% | 18.830 |
| Gretel | 0.2 structured | 49.5% | 62.6% | 62.6% | 1.26% | 0.119 |
| Gretel | Presidio | 64.7% | 47.7% | 46.2% | 8.63% | 10.111 |
| Gretel | scrubadub | 13.0% | 22.0% | 22.0% | 0.31% | 0.222 |
| Nemotron | Veilspan 0.1.0 | 44.0% | 55.6% | 55.6% | 0.24% | 20.905 |
| Nemotron | 0.2 balanced | 59.3% | 68.0% | 68.0% | 0.31% | 23.951 |
| Nemotron | 0.2 high recall | 76.5% | 59.9% | 59.9% | 3.87% | 34.251 |
| Nemotron | 0.2 structured | 26.7% | 39.1% | 39.1% | 0.07% | 0.321 |
| Nemotron | Presidio | 66.3% | 54.3% | 52.2% | 3.61% | 22.207 |
| Nemotron | scrubadub | 12.3% | 17.4% | 17.4% | 0.13% | 0.330 |

## Reading the numbers

- **Exact matching** scores half-open Python character offsets, ignoring category names. Duplicate detections count once. We merge overlaps transitively for every detector, retaining adjacent spans. This treats two detections that overlap as one mask. The raw metric in the JSON also scores the original boundaries. Micro precision divides exact matches by predicted spans, recall divides by annotated spans and F1 is their harmonic mean.
- **Coverage** counts the share of sensitive values with every character covered by the union of predicted spans, including whitespace. A partial match leaves some characters visible. A miss has no detected overlap. One large mask can cover multiple values yet earn no exact matches.
- **Direct identifiers** reports coverage for a fixed subset of 18 annotation types covering names, contact details, addresses, birth dates and identifiers. See [the fixed list](corpus.py) and the JSON. It is a diagnostic subset, not a compliance standard.
- **Documents with misses** divides documents with any exposed annotated character by documents containing annotations. **Exposed characters** measures the share of annotated characters left visible. **Extra masking** measures the share of unannotated characters flagged. Annotations can be incomplete.
- **Uncertainty** uses 2,000 paired bootstrap samples of documents with seed 20261226. Each sample rescores the difference in micro full coverage relative to 0.1.0. The 2.5th and 97.5th percentiles describe sampling variation within each dataset. They do not account for domain shifts, synthetic templates or annotation errors.
- **Timing** uses a fresh interpreter per detector per pass, rotating the execution order across three passes. We record imports through the first example with cached models. We snapshot resident memory after warm-up, including child processes. This is process RSS, not peak memory. Shared pages may count twice. Each dataset gets ten warm-up calls, followed by sequential processing of each document. We pool latencies for the median and nearest-rank p95 and p99. Throughput is the median of the per-pass rates, computed from total timed duration. Single-document calls include conversion to spans and Veilspan’s local process and placeholder work. Dataset I/O, scoring and round-trip verification are excluded. Timings vary with background activity, thermal limits and document lengths. See the per-pass measurements in the JSON.
- **Integrity** requires identical span lists across repeated passes. For every Veilspan configuration we also check that each character offset selects its original value and that restoring all placeholders returns the exact original text. The other libraries are measured as span detectors. We do not assess their replacement or restoration behavior.

## Datasets and attribution

- [Gretel PII Masking EN v1](https://huggingface.co/datasets/gretelai/gretel-pii-masking-en-v1/tree/e06eb1499ca8d54470f085021cd8e54f9efac7fd), Gretel, [Apache-2.0](https://www.apache.org/licenses/LICENSE-2.0). Each annotated literal must appear exactly once. For labels with multiple types we use the first.
- [Nemotron-PII](https://huggingface.co/datasets/nvidia/Nemotron-PII/tree/b70ffaf5ff39e079776134c5bf4381f00a9fd1ed), NVIDIA Corporation, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We use supplied offsets and verify each annotation after case folding and string conversion. We use the first row per eligible UID because the source contains repeated IDs.

We checked the SHA-256 digest of each pinned test file. The first 500 rows per corpus form the original sample. We excluded the first 1,000 rows and their IDs and exact texts from the new sample because earlier experiments used those records. We sorted the remaining unique IDs by a deterministic hash. The first 1,000 IDs in that order were used to assess an earlier candidate. We improved address and form recognition after that check, so those rows, their IDs and matching texts were also excluded from the final comparison. We took the next 1,000 scorable, text-distinct documents per dataset and recorded a digest of their row indices. No detector output influences selection. No rows in the selected samples needed to be dropped for invalid annotations. We publish aggregates only.

## Reproduce

Measured on December 26, 2026, Windows x64, Intel Core i7-12650H, Python 3.12.10. The two Veilspan versions were installed in separate environments. The official [Desert Ant CLI 1.4.0](https://github.com/Desert-Ant-Labs/desert-ant-cli/releases/tag/v1.4.0) used core 7.1.1 and Redact v0.4.3 with the default 0.6 neural threshold. Model-backed detection is powered by [Desert Ant Labs](https://desertant.com). See [license and privacy](../README.md#license-and-privacy).

[Presidio Analyzer 2.2.366](https://github.com/microsoft/presidio) used the default English recognizers with spaCy 3.8.21 and en_core_web_sm 3.8.0, both standalone and inside high recall. [scrubadub 2.0.1](https://github.com/LeapBeyond/scrubadub) used the default Scrubber. No raw examples or predictions are included in the reports.

The comparison needs an installed **0.2.0** candidate wheel or release. The public 0.1.0 package alone cannot run the new modes. From the project root with [uv](https://docs.astral.sh/uv/), the official CLI on PATH (or `VEILSPAN_CLI` set), and the 0.2.0 wheel in `dist/`, run the following. On Windows replace `bin/python` with `Scripts/python.exe`.

```sh
uv venv .cache/v01 --python 3.12
uv pip install --python .cache/v01/bin/python veilspan==0.1.0 psutil==7.1.3
uv venv .cache/eval --python 3.12
uv pip install --python .cache/eval/bin/python -r benchmarks/requirements.txt pytest dist/veilspan-0.2.0-py3-none-any.whl
.cache/eval/bin/python -m pytest benchmarks/test_metrics.py
.cache/eval/bin/python benchmarks/compare.py --baseline-python .cache/v01/bin/python
.cache/eval/bin/python benchmarks/batch.py
.cache/eval/bin/python benchmarks/profiles.py
```

The comparison script downloads the two pinned datasets into `.cache/`. Pass `--smoke` to check the first 30 examples of each original sample without writing results. A full run rewrites the three versioned reports when all three commands are run. The [v0.1.0 report](results.json) remains unchanged.
