# Local PII detection benchmark

On December 26, 2026 we measured three Python interfaces on the same 1,000 synthetic English documents. Each row is one warm run of 500 documents. Metrics cover all annotated categories. Some categories, including occupations and dates, are outside the scope of particular detectors.

| Dataset | Detector | Precision | Recall | F1 | Fully covered | Extra masking | Median ms | p95 ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Gretel | Veilspan | 75.1% | 37.8% | 50.3% | 38.8% | 0.66% | 13.44 | 23.58 |
| Gretel | Presidio | 40.7% | 53.5% | 46.2% | 64.7% | 8.63% | 9.37 | 24.98 |
| Gretel | scrubadub | 91.3% | 12.5% | 22.0% | 13.0% | 0.31% | 0.21 | 0.50 |
| Nemotron | Veilspan | 80.1% | 42.5% | 55.6% | 44.0% | 0.24% | 20.33 | 52.30 |
| Nemotron | Presidio | 52.0% | 52.3% | 52.2% | 66.3% | 3.61% | 18.64 | 48.37 |
| Nemotron | scrubadub | 72.8% | 9.9% | 17.4% | 12.3% | 0.13% | 0.45 | 1.07 |

[Machine-readable results](results.json) include per-category counts. No document text or model outputs are redistributed.

**Check the categories that matter to you.** On Nemotron, Veilspan covered 172 of 174 emails and all 101 phone numbers. It fully covered just 2 of 95 street addresses, where an uncovered space between separately masked parts counts as a miss. Treat these results as a starting point for tests with your own formats. No tool here caught everything.

## How we scored

- We used the first 500 records in file order from each pinned test split, with no tuning or dropped rows. All tools saw the same original strings. We compared sets of half-open Python character spans, ignoring entity type. Duplicate spans count once. Different overlapping spans remain separate.
- Exact micro precision divides matching boundaries by all predicted spans. Recall divides matches by all annotated spans. F1 is their harmonic mean. For example, separate first and last names earn no exact match against a single full-name annotation.
- Full coverage counts an annotation only if the union of detections covers every character, including internal whitespace. Extra masking is the share of unannotated characters inside detections. These metrics score predicted spans, including for tools that offer multiple replacement policies. Annotations can be incomplete.
- We warmed each detector with 10 calls before timing one sequential call per document, including conversion to spans and Veilspan's local process communication. Model startup, downloads and scoring are excluded. p95 uses nearest rank. Time depends on hardware, background activity and document length.
- We tested one configuration per library. Results describe these samples, not all languages or production data. The datasets are synthetic and may share generation patterns.

## Data and attribution

- [Gretel PII Masking EN v1](https://huggingface.co/datasets/gretelai/gretel-pii-masking-en-v1/tree/e06eb1499ca8d54470f085021cd8e54f9efac7fd), Gretel, [Apache-2.0](https://www.apache.org/licenses/LICENSE-2.0). We located each annotated literal in its text and verified that it occurred exactly once. The sample has 2,178 distinct spans.
- [Nemotron-PII](https://huggingface.co/datasets/nvidia/Nemotron-PII/tree/b70ffaf5ff39e079776134c5bf4381f00a9fd1ed), NVIDIA Corporation, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We used the supplied offsets and verified the corresponding text after case folding and string conversion. The sample has 4,086 distinct spans. We report derived aggregates only.

## Reproduce

Run from the repository root with [uv](https://docs.astral.sh/uv/) and [Desert Ant CLI 1.4.0](https://github.com/Desert-Ant-Labs/desert-ant-cli/releases/tag/v1.4.0) on PATH. The CLI uses core 7.1.1 and Redact v0.4.3. PII detection in Veilspan is powered by [Desert Ant Labs](https://desertant.com). See the [license and privacy notes](../README.md#license-and-privacy).

```sh
uv run --no-project --python 3.12 --with . --with pytest --with-requirements benchmarks/requirements.txt python -m pytest benchmarks/test_metrics.py
uv run --no-project --python 3.12 --with . --with-requirements benchmarks/requirements.txt python benchmarks/compare.py
```

The script downloads both test files into `.cache/`, verifies SHA-256 digests, and rewrites `benchmarks/results.json`. The recorded run used Python 3.12.10 on Windows x64 with an Intel Core i7-12650H. Veilspan 0.1.0 used its default threshold. [Presidio Analyzer](https://github.com/microsoft/presidio) 2.2.366 used its English recognizers with spaCy 3.8.21 and en_core_web_sm 3.8.0. [scrubadub](https://github.com/LeapBeyond/scrubadub) 2.0.1 used the default Scrubber.
