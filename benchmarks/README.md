# Redaction benchmarks

[Interactive leaderboard](https://sanketpatel32.github.io/veilspan/benchmarks/) · [Redaction speed](#short-message-speed) · [Mode guide](https://sanketpatel32.github.io/veilspan/benchmarks/#modes) · [Retest CSV](results-retest-v0.2.0.csv) · [Retest JSON](results-retest-v0.2.0.json) · [Age review](age-review.md)

[Veilspan 0.2.0 is available on PyPI](https://pypi.org/project/veilspan/0.2.0/). In these studies, “preview” identifies the build used when we took the measurements. Different studies used different development builds. The filter for released tools shows only versions published at the time of each study.

## Preview retest

Balanced scored **59.74% exact F1** on 15,752 English documents with 81,100 target values. We retested three Veilspan modes before release on six datasets we used during development. The reference rows for Veilspan 0.1.0, Presidio and scrubadub retain the original measurements on those exact records. Use these results to compare behavior on known data. A separate [age review](age-review.md) covers later changes.

| Rank | Configuration | Exact F1 | Precision | Recall | Doc miss rate | Exposed | Extra masking |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | Veilspan Balanced (preview) | **59.74%** | 62.25% | 57.42% | 84.71% | 30.07% | 1.85% |
| 2 | Veilspan High Recall (preview) | 52.46% | 43.76% | **65.49%** | **55.66%** | **14.92%** | 7.51% |
| 3 | Veilspan Structured (preview) | 51.09% | **75.53%** | 38.60% | 93.85% | 56.77% | 0.90% |
| 4 | Veilspan 0.1.0 | 42.64% | 50.50% | 36.89% | 96.03% | 49.21% | 1.19% |
| 5 | Presidio + spaCy small | 41.85% | 36.48% | 49.07% | 85.43% | 32.58% | 7.11% |
| 6 | scrubadub | 18.82% | 68.28% | 10.91% | 99.59% | 79.71% | **0.78%** |

F1, precision and recall count exact character boundaries across all categories. Higher is better. Lower is better in the last three columns. Doc miss rate counts positive documents where any sensitive character stayed visible. Exposed measures the share of annotated characters still visible. Extra masking measures the share of other characters hidden. We sum counts across datasets before calculating each rate.

### What changed in the retest

- Balanced improved from 53.46% to 59.74% exact F1. The gain was uneven. On Ylemis India it rose from 38.11% to 63.29%. On Gretel PII it fell from 74.53% to 73.79%. A full name can be masked together when the reference marks first and last names separately.
- On Tamarillo, Balanced fully masked 75 of 89 labeled API keys, 59 of 73 passwords and 85 of 85 credentialed database URLs. Its earlier build missed all 89 API keys. Continue to use a dedicated secrets scanner.
- High Recall still left at least one annotated character in 7,970 of 14,320 documents with target values. Of 100 separate synthetic controls with no personal data, Structured flagged 0, Balanced flagged 24 and High Recall flagged 58.

The retested wheel has SHA-256 `534577646fc7cd410a8f0f11751e88c633d9970f9fbedfcc21ebf39d050b0a36`. Each mode was called through the installed Python API. We checked restoration and offsets. The [JSON](results-retest-v0.2.0.json) identifies each row's source, dataset revisions, row-selection digests, field counts and 95% paired document bootstrap intervals for pooled F1. The [CSV](results-retest-v0.2.0.csv) contains rates as fractions, counts and provenance for every workload.

### Preview speed

These timings are from one warm pass on a Windows x64 PC with Python 3.12.10. The preview modes use the same six workloads. Setup and downloads are excluded. The [original speed ranking](https://sanketpatel32.github.io/veilspan/benchmarks/?sample=expanded&sort=docs_s#benchmarks) compares all six configurations using three passes and an earlier preview build.

| Preview mode | Documents/s | Median | P95 |
| --- | ---: | ---: | ---: |
| Structured | **1,547.6** | **0.373 ms** | **1.896 ms** |
| Balanced | 24.8 | 30.006 ms | 91.248 ms |
| High Recall | 18.1 | 41.594 ms | 130.398 ms |

## Short message speed

How quickly can I get a masked string back? We timed six configurations on the same **120 short English messages** and checked their detection results against 431 labeled values. [Sort the results](https://sanketpatel32.github.io/veilspan/benchmarks/?sample=short) or download the [CSV](short-text.csv) and [JSON](short-text.json).

| Configuration | Messages/s | Range/s | Median ms | P95 ms | Exact matches | Precision | Recall | Exact F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Veilspan Structured (preview) | **7,533.5** | 6,618.8–7,582.1 | 0.107 | 0.344 | 219 | **71.34%** | 50.81% | 59.35% |
| scrubadub 2.0.1 | 3,068.1 | 2,602.9–3,223.7 | 0.189 | 1.441 | 47 | 71.21% | 10.90% | 18.91% |
| Microsoft Presidio + spaCy small | 114.4 | 92.2–115.1 | 8.122 | 20.648 | 209 | 32.06% | 48.49% | 38.60% |
| Veilspan Balanced (preview) | 70.5 | 69.5–78.0 | 12.337 | 23.294 | 270 | 57.08% | 62.65% | **59.73%** |
| Veilspan 0.1.0 | 60.8 | 56.3–73.3 | 13.867 | 30.478 | 136 | 39.08% | 31.55% | 34.92% |
| Veilspan High Recall (preview) | 52.2 | 42.5–52.5 | 18.283 | 37.298 | 310 | 42.88% | **71.93%** | 53.73% |

The Structured preview handled 2.46 times as many messages per second as scrubadub. High Recall found 91 more exact matches than Structured. Among [released tools](https://sanketpatel32.github.io/veilspan/benchmarks/?sample=short&released=1), scrubadub was fastest and Microsoft Presidio had the highest recall and F1 on this sample. The broader [accuracy retest](#preview-retest) uses different records and an earlier preview. A small speed test cannot settle which detector is best for your data.

### What we timed

- **Messages.** We took the first 20 eligible messages in file order from each of the [six pinned sources](#datasets-and-attribution). We accepted 40–600 characters, used the same source-specific annotation and language checks as the corpus loaders, skipped invalid annotations and duplicate texts, and interleaved the six sources. The 120 distinct messages totaled 33,026 characters (275 on average). Some records can overlap earlier studies and development data.
- **Python calls.** Veilspan returned `redacted_text`. [Microsoft Presidio Analyzer](https://github.com/microsoft/presidio) with spaCy small passed its detections to [Presidio Anonymizer](https://pypi.org/project/presidio-anonymizer/2.2.366/) and returned `.text`. Both components used 2.2.366. [scrubadub](https://scrubadub.readthedocs.io/en/stable/) 2.0.1 used its default `Scrubber.clean`. All tools used local inference. Only Veilspan created a reversible mapping in this test.
- **Timing.** On December 26, 2026 UTC we used Python 3.12.10 on one Windows x64 PC with an Intel Core i7-12650H. Each configuration ran alone in its own process. After 12 warm-up calls we reused the same client for three sequential passes, one message per call. Throughput is the median of the three rates. The range shows the slowest and fastest passes. Median and P95 use all 360 timings per configuration. We excluded setup, downloads, I/O outside the call, restoration and scoring. The browser worker has different overhead.
- **Checks.** Every call returned non-empty text. We checked for identical outputs across passes, verified Veilspan restoration and scored detector positions separately using [the existing exact-match rules](#reading-the-numbers). Exact recall counts labels with both boundaries matched, excluding partial matches. It does not guarantee that the final text is safe to share.

### Reproduce the short test

Use the official CLI and cached model described under [Reproduce](#reproduce). These commands create isolated environments for the release and the same preview wheel used by the playground. On Windows use `Scripts/python.exe` in place of `bin/python`. The first run downloads any missing dataset files to `.cache/`.

```sh
uv venv .cache/v01 --python 3.12
uv pip install --python .cache/v01/bin/python veilspan==0.1.0 psutil==7.1.3
uv venv .cache/short --python 3.12
uv pip install --python .cache/short/bin/python -r benchmarks/requirements.txt presidio-anonymizer==2.2.366 try/vendor/veilspan-0.2.0-py3-none-any.whl
.cache/short/bin/python -I benchmarks/short_text.py --baseline .cache/v01/bin/python --output .cache/short-text
```

The [runner](short_text.py) writes aggregate JSON and CSV. The JSON includes the wheel digest, package versions, dataset revisions, selection digests and individual pass rates. Rates vary with the hardware, CPU load and message mix.

## Original three-run study

[Original leaderboard](https://sanketpatel32.github.io/veilspan/benchmarks/?sample=expanded#benchmarks) · [Original CSV](results-expanded-v0.2.0.csv) · [Original JSON](results-expanded-v0.2.0.json) · [Earlier JSON](results-v0.2.0.json)

We ran six configurations on **15,752 distinct English documents with 81,100 labeled values** from six datasets. These are fresh records, separate from the [earlier 3,000-document comparison](#earlier-leaderboard). We ran each detector three times and checked that its outputs repeated. The [released-only comparison](https://sanketpatel32.github.io/veilspan/benchmarks/?sample=expanded&released=1#benchmarks) excludes all three preview modes.

Balanced, High Recall and Structured are modes of the same Veilspan v0.2.0 package. Start with Balanced for mixed text. Use High Recall for review workflows where missing an identifier costs more than masking extra words. Structured uses rules alone for predictable fields in logs and forms. It can leave names visible. [Use the Python guide](https://sanketpatel32.github.io/veilspan/guide/#modes) to try each mode.

## Leaderboard

This table and the workload breakdowns below preserve the original three-run study. See the [preview retest](#preview-retest) for the updated accuracy ranking.

Ranks use pooled exact-match F1. **Bold** marks the best observed result in each column. Lower is better for document miss rate and memory. The sources have different label policies. Give the [per-dataset results](#results-by-dataset) more weight when one workload resembles yours.

| Rank | Configuration | Exact F1 | Precision | Recall | Doc miss rate | Docs/s | Memory (MiB) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | Veilspan Balanced (preview) | **53.46%** | 56.22% | 50.95% | 88.02% | 17.6 | 91.3 |
| 2 | Veilspan High Recall (preview) | 48.25% | 40.26% | **60.19%** | **68.25%** | 15.2 | 213.6 |
| 3 | Veilspan 0.1.0 | 42.64% | 50.50% | 36.89% | 96.03% | 19.6 | 90.8 |
| 4 | Presidio + spaCy small | 41.85% | 36.48% | 49.07% | 85.43% | 25.8 | 157.8 |
| 5 | Veilspan Structured (preview) | 35.81% | 66.19% | 24.55% | 96.91% | **1,746.6** | **35.9** |
| 6 | scrubadub | 18.82% | **68.28%** | 10.91% | 99.59% | 1,235.9 | 159.8 |

Among the three released configurations we tested, Veilspan v0.1.0 had the highest exact F1 (42.64%). Presidio led recall (49.07%) and scrubadub processed the most documents per second (1,235.9).

Veilspan Balanced improved exact F1 by **10.82 percentage points** over v0.1.0 (paired 95% bootstrap interval +10.50 to +11.16 points). High Recall had the lowest document miss rate, yet left at least one annotated character visible in 9,774 of the 14,320 documents with target labels (68.25%). This strict definition includes whitespace.

### Results by dataset

The following table shows exact F1 on each dataset. Select a dataset for all its measurements. The three named Veilspan modes are previews. Nemotron contributes 42,739 of the 81,100 labels, so it has more influence on the combined score than a dataset with fewer labeled values.

| Dataset | Docs | Labels | v0.1.0 | Balanced | High Recall | Structured | Presidio | scrubadub |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [Gretel](https://sanketpatel32.github.io/veilspan/benchmarks/?dataset=gretel&sample=expanded#benchmarks) | 2,000 | 8,614 | 49.64% | **74.53%** | 65.37% | 63.03% | 49.87% | 24.08% |
| [Nemotron](https://sanketpatel32.github.io/veilspan/benchmarks/?dataset=nemotron&sample=expanded#benchmarks) | 5,000 | 42,739 | 56.85% | **69.17%** | 59.19% | 40.97% | 52.33% | 18.86% |
| [Gretel Finance](https://sanketpatel32.github.io/veilspan/benchmarks/?dataset=finance&sample=expanded#benchmarks) | 2,891 | 12,853 | 13.78% | 25.28% | 23.95% | **25.76%** | 19.86% | 6.39% |
| [Ylemis India](https://sanketpatel32.github.io/veilspan/benchmarks/?dataset=ylemis&sample=expanded#benchmarks) | 3,655 | 14,858 | 37.53% | 38.11% | **53.95%** | 11.31% | 49.57% | 28.13% |
| [Mozilla Chat](https://sanketpatel32.github.io/veilspan/benchmarks/?dataset=mozilla&sample=expanded#benchmarks) | 1,895 | 1,016 | 34.87% | 42.24% | **45.08%** | 28.59% | 41.94% | 6.50% |
| [Tamarillo Agent](https://sanketpatel32.github.io/veilspan/benchmarks/?dataset=tamarillo&sample=expanded#benchmarks) | 311 | 1,020 | 14.12% | 19.21% | **21.53%** | 20.60% | 20.44% | 10.47% |

### Speed after warm-up

In this study, Presidio Analyzer and scrubadub returned detection positions. Veilspan also generated placeholders. Use the [short message speed test](#short-message-speed) to compare complete masked text from each tool. The input lengths and preview builds differ, so avoid comparing rates across these two studies.

Throughput is the median of three sequential passes. The range spans the slowest and fastest pass. Median, P95 and P99 are single-document times in milliseconds across all three passes. First result includes loading with cached weights. Downloads are excluded. Different hardware, document lengths and system load can change the order.

| Configuration | Docs/s | Range (docs/s) | Chars/s | Median ms | P95 ms | P99 ms | First ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Structured | 1,746.6 | 1,415.4–1,962.8 | 1,115,089 | 0.276 | 1.854 | 4.623 | 55.808 |
| scrubadub | 1,235.9 | 1,168.1–1,473.5 | 789,016 | 0.495 | 2.434 | 4.65 | 5,579.595 |
| Presidio | 25.8 | 23.4–29.2 | 16,495 | 24.861 | 101.085 | 152.23 | 5,179.636 |
| v0.1.0 | 19.6 | 14.3–20.4 | 12,523 | 33.133 | 160.82 | 342.392 | 197.203 |
| Balanced | 17.6 | 16.9–18.6 | 11,260 | 33.909 | 155.072 | 334.339 | 187.98 |
| High Recall | 15.2 | 13.7–15.3 | 9,691 | 42.554 | 184.801 | 379.377 | 4,988.052 |

### Matching quality and unnecessary masking

The final column counts documents without target labels where the detector flagged at least one span. These 1,432 cases include hard negatives and details that some datasets intentionally keep. A flagged document can contain unannotated private data. The separate 100-message control test uses fixed templates.

| Configuration | F1, 95% interval | Exposed characters | Extra masking | Flagged out of 1,432 |
| --- | ---: | ---: | ---: | ---: |
| Balanced | 53.03%–53.88% | 37.06% | 1.78% | 839 (58.6%) |
| High Recall | 47.86%–48.64% | 20.17% | 7.48% | 1,292 (90.2%) |
| v0.1.0 | 42.20%–43.06% | 49.21% | 1.19% | 617 (43.1%) |
| Presidio | 41.47%–42.24% | 32.58% | 7.11% | 1,206 (84.2%) |
| Structured | 35.36%–36.31% | 72.04% | 0.83% | 359 (25.1%) |
| scrubadub | 18.44%–19.21% | 79.71% | 0.78% | 148 (10.3%) |

### Where to check the output

These are the two most frequent types left partly or fully visible by Balanced on each dataset. Counts are missed values divided by labeled values of that type. Label definitions vary across sources, so a frequent miss can reflect the source’s policy as well as a detector limitation.

| Dataset | Most missed | Next most missed |
| --- | --- | --- |
| Gretel | name (380 of 385) | medical record number (228 of 1,105) |
| Nemotron | occupation (1,910 of 1,921) | company name (1,623 of 2,533) |
| Gretel Finance | name (3,228 of 3,489) | company (3,216 of 3,476) |
| Ylemis India | name (3,344 of 3,647) | address (1,486 of 1,486) |
| Mozilla Chat | date of birth (209 of 325) | name (98 of 241) |
| Tamarillo Agent | name (217 of 237) | API key (89 of 89) |

In this earlier study on Ylemis, Balanced masked part of 1,357 addresses and missed the other 129 entirely. High Recall fully masked 5 of 1,486 addresses. In that run on Tamarillo, both Structured and Balanced left every annotated API key untouched. Use dedicated secrets scanning for logs and review addresses before sharing.

For definitions and limitations, see [scoring](#reading-the-numbers) and [dataset attribution](#datasets-and-attribution). Download the [spreadsheet](results-expanded-v0.2.0.csv) to compare all 42 configuration and workload combinations.

## Earlier leaderboard

The tables below describe the earlier two-dataset study. [Compare the earlier holdout](https://sanketpatel32.github.io/veilspan/benchmarks/?sample=heldout&dataset=both#benchmarks) or [inspect the original v0.1.0 report](https://github.com/sanketpatel32/veilspan/tree/v0.1.0/benchmarks). Changes in text length, system load and task mix make direct speed comparisons between studies unreliable.

Ranked by exact-match F1 across 2,000 held-out documents with 12,777 labeled values. **Bold** marks the best observed result in each column. Higher is better except for document miss rate and memory use.

| Rank | Configuration | Exact F1 | Precision | Recall | Doc miss rate | Docs/s | Memory (MiB) |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | Veilspan Balanced (preview) | **71.34%** | 83.98% | 62.00% | 80.50% | 48.5 | 81.4 |
| 2 | Veilspan High recall (preview) | 61.32% | 58.57% | **64.35%** | **59.70%** | 32.1 | 204.5 |
| 3 | Veilspan 0.1.0 | 55.14% | 80.10% | 42.04% | 97.60% | 49.5 | 80.9 |
| 4 | Presidio + spaCy small | 51.74% | 51.22% | 52.27% | 85.55% | 59.6 | 148.6 |
| 5 | Veilspan Structured (preview) | 49.46% | **85.79%** | 34.74% | 95.75% | **3,655.3** | **26.2** |
| 6 | scrubadub | 20.69% | 79.21% | 11.90% | 99.75% | 2,846.8 | 150.1 |

Among the [released configurations on the earlier holdout](https://sanketpatel32.github.io/veilspan/benchmarks/?sample=heldout&released=1#benchmarks), Veilspan 0.1.0 leads on F1 and precision. Presidio has the highest recall and fewest documents with misses. Scrubadub is fastest.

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
- **Uncertainty** uses 2,000 paired bootstrap samples of documents with seed 20261226. For expanded exact F1, each draw preserves the document count of each dataset and scores the same sampled documents for every detector. We recompute micro F1 and its difference from v0.1.0, then report the 2.5th and 97.5th percentiles. We also bootstrap the change in full coverage separately for each dataset. These intervals describe sampling variation within the fixed mix. They do not account for domain shifts, synthetic templates or annotation errors.
- **Timing** uses a fresh interpreter per detector per pass, rotating the execution order across three passes. We record imports through the first example with cached models. We snapshot resident memory after warm-up, including child processes. This is process RSS, not peak memory. Shared pages may count twice. Each dataset gets ten warm-up calls, followed by sequential processing of each document. We pool latencies for the median and nearest-rank p95 and p99. Throughput is the median of the per-pass rates, computed from total timed duration. Single-document calls include conversion to spans and Veilspan’s local process and placeholder work. Dataset I/O, scoring and round-trip verification are excluded. Timings vary with background activity, thermal limits and document lengths. See the per-pass measurements in the JSON.
- **Integrity** requires identical span lists across repeated passes. For every Veilspan configuration we also check that each character offset selects its original value and that restoring all placeholders returns the exact original text. The other libraries are measured as span detectors. We do not assess their replacement or restoration behavior.

## Datasets and attribution

- [Gretel PII Masking EN v1](https://huggingface.co/datasets/gretelai/gretel-pii-masking-en-v1/tree/e06eb1499ca8d54470f085021cd8e54f9efac7fd), Gretel, [Apache-2.0](https://www.apache.org/licenses/LICENSE-2.0). Each annotated literal must appear exactly once. For labels with multiple types we use the first.
- [Nemotron-PII](https://huggingface.co/datasets/nvidia/Nemotron-PII/tree/b70ffaf5ff39e079776134c5bf4381f00a9fd1ed), NVIDIA Corporation, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We use supplied offsets and verify each annotation after case folding and string conversion. We use the first row per eligible UID because the source contains repeated IDs.
- [Gretel synthetic financial documents](https://huggingface.co/datasets/gretelai/synthetic_pii_finance_multilingual/tree/7b844d16738527a04264f50214cb426a4cea0897), Gretel, [Apache-2.0](https://www.apache.org/licenses/LICENSE-2.0). We use all 2,891 English test records and their provided spans. The data includes company names. We retain overlapping annotations in 88 documents. Because predictions are merged, a detector cannot match both boundaries of every overlapping label.
- [Ylemis India-PII Benchmark](https://huggingface.co/datasets/Pranshurs/ylemis-india-pii-benchmark/tree/dafb239bab71cd336549de70d3328afc5a1cb652), Pranshurs / Ylemis, [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). We select only `en-IN` and keep the first copy of each text, removing 1,072 duplicates. The resulting slice emphasizes Indian names, address formats and IDs. It cannot be compared directly with the publisher’s full multilingual leaderboard.
- [Smart Window PII Guard](https://huggingface.co/datasets/Mozilla/smart-pii-redactor-data/tree/13c869fa4e7cdfdb97fb89953d58952240472096), Mozilla, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We select English messages marked `project-generated` in the test split. We exclude borrowed examples and 40 messages with `IGNORE` spans. We score the six replacement labels, leaving the publisher’s keep labels outside the targets. This slice includes hand-written and adversarial examples.
- [Agent PII & Developer Secrets](https://huggingface.co/datasets/Tamarillo/agent-pii-secrets-2026/tree/6aff3d2484475f14b6cbb633308b083153d1a5e4), Tamarillo, [Apache-2.0](https://www.apache.org/licenses/LICENSE-2.0). We take the English subset of the Phi-4 out-of-distribution test split. The slice includes synthetic credentials, agent inputs, clinical referrals and hard negatives. These general-purpose detectors do not replace a dedicated secrets scanner.

We verify each pinned file’s SHA-256 checksum. For Gretel and Nemotron, the first 500 records per corpus form the original sample. We reserve the first 1,000 rows and their IDs and texts for earlier experiments, then order the remaining distinct IDs by a deterministic hash. The first 1,000 in that order informed earlier changes to address and form recognition. The next 1,000 form the earlier holdout. The expanded test takes the next 2,000 Gretel and 5,000 Nemotron records, plus the four additional sources above.

We checked that none of the 15,752 texts are exact duplicates of one another or of the reserved texts. Similar templates and related language can still recur. We did not use detector outputs to select documents or adjust detector rules during this comparison. The [loader](expanded.py) normalizes some category names for the field breakdown. Exact matching uses offsets only. The JSON records selection digests, exclusions and aggregate measurements. We publish no source records, mappings or per-document predictions.

## Reproduce

Measured on December 26, 2026, Windows x64, Intel Core i7-12650H, Python 3.12.10. The two Veilspan versions were installed in separate environments. The official [Desert Ant CLI 1.4.0](https://github.com/Desert-Ant-Labs/desert-ant-cli/releases/tag/v1.4.0) used core 7.1.1 and Redact v0.4.3 with the default 0.6 neural threshold. Model-backed detection is powered by [Desert Ant Labs](https://desertant.com). See [license and privacy](../README.md#license-and-privacy).

We timed the candidate with the CLI and models already installed. The subsequent setup change fetches missing components on first use. We compared the two installations separately on 12 evenly spaced records from each dataset and found identical detected spans and correct restoration for all three Veilspan modes (216 comparisons). The speed tables exclude first-time downloads.

[Presidio Analyzer 2.2.366](https://github.com/microsoft/presidio) used the default English recognizers with spaCy 3.8.21 and en_core_web_sm 3.8.0, both standalone and inside high recall. [scrubadub 2.0.1](https://github.com/LeapBeyond/scrubadub) used the default Scrubber. No raw examples or predictions are included in the reports.

For a new comparison, install **0.2.0** from PyPI alongside the isolated 0.1.0 baseline. The release includes changes since the earlier studies, so expect differences. From the project root use [uv](https://docs.astral.sh/uv/) with the official CLI on PATH or `VEILSPAN_CLI` set. On Windows replace `bin/python` with `Scripts/python.exe`.

```sh
uv venv .cache/v01 --python 3.12
uv pip install --python .cache/v01/bin/python veilspan==0.1.0 psutil==7.1.3
uv venv .cache/eval --python 3.12
uv pip install --python .cache/eval/bin/python -r benchmarks/requirements.txt pytest veilspan==0.2.0
.cache/eval/bin/python -m pytest benchmarks/test_metrics.py benchmarks/test_report.py benchmarks/test_expanded.py
node --test benchmarks/leaderboard.test.cjs

# Regenerate the expanded results after verifying the published snapshot
.cache/eval/bin/python benchmarks/compare.py --baseline-python .cache/v01/bin/python --expanded
.cache/eval/bin/python benchmarks/summary.py

# Earlier study and standalone checks
.cache/eval/bin/python benchmarks/compare.py --baseline-python .cache/v01/bin/python
.cache/eval/bin/python benchmarks/batch.py
.cache/eval/bin/python benchmarks/profiles.py
```

The comparison script downloads the selected datasets into `.cache/`. Pass `--smoke` to check 30 examples per dataset without writing a report. The expanded run writes its own JSON. Run `summary.py` to regenerate the 42-row spreadsheet with rates as fractions. The earlier study commands regenerate the two-dataset, batch and profile reports. Reruns can change timings. The [v0.1.0 report](results.json) remains unchanged.
