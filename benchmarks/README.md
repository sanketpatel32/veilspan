# Redaction benchmarks

[RC5 performance](#rc5-performance) · [Asyncio](#asyncio) · [Accuracy](#rc3-compared-with-rc2) · [HTTP endpoints](#http-endpoints) · [Native engines](#engine-comparison) · [Published comparison](https://sanketpatel32.github.io/veilspan/benchmarks/) · [Age check](age-review.md)

## RC5 performance

RC5 processed the 754-document sample **51% faster** than RC4 and used 31% less CPU time on the same input. The largest gains came from restoring and summarizing prepared results. With the native helpers disabled, the 1,000-term lookup improved 3.57×. Peak memory varied by workload, rising by up to 0.61 MiB in native runs.

Times are median wall milliseconds per complete pass. A speedup of 2× means twice the throughput. CPU and peak working-set changes are RC5 minus RC4 for native installs. The last column compares the same wheels with both accelerators disabled.

| Workload | RC4 ms | RC5 ms | Speedup | CPU time | RAM Δ MiB | Portable speedup |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Short messages | 12.411 | 9.457 | 1.31× | -18.5% | +0.61 | 1.21× |
| 500-line log | 10.093 | 9.337 | 1.08× | -7.9% | +0.14 | 1.22× |
| 1,000 terms | 0.598 | 0.525 | 1.14× | -18.4% | +0.38 | 3.57× |
| Dense overlaps | 23.748 | 11.692 | 2.03× | -54.0% | +0.14 | 1.34× |
| Six panels | 162.580 | 107.484 | 1.51× | -31.4% | +0.43 | 1.23× |
| Plain messages | 0.774 | 0.700 | 1.10× | -11.8% | +0.05 | 1.19× |
| Unicode | 14.976 | 7.354 | 2.04× | -48.2% | +0.01 | 1.13× |
| Credentials | 7.499 | 6.647 | 1.13× | -11.8% | +0.07 | 1.23× |
| Healthcare | 19.485 | 15.464 | 1.26× | -20.0% | +0.39 | 1.31× |
| Finance | 10.877 | 7.283 | 1.49× | -32.2% | +0.25 | 1.32× |
| Email list | 6.463 | 4.326 | 1.49× | -28.5% | -0.27 | 1.53× |
| Email list, text only | 5.649 | 2.830 | 2.00× | -49.6% | -0.11 | 1.49× |
| Restore and summarize | 0.954 | 0.279 | 3.41× | -71.9% | +0.04 | 3.46× |

The default install’s weighted resource score went from 78.11 to 99.81 out of 100. The portable score went from 79.78 to 99.81. We scored each metric as 100 times the better median divided by that candidate’s median, weighted by elapsed time (40%), CPU time (30%) and peak process memory (30%). The final score averages the 13 workloads equally. It depends on this comparison and workload mix. Accuracy is checked separately.

### What the test covers

- One Windows 11 x64 machine running CPython 3.12.10. We pinned each worker to logical CPU 4 and timed one worker at a time. Each wheel and workload had its own process, with a warm-up followed by eight trials in alternating order. Each trial ran at least three complete passes and consumed at least 320 ms of process CPU time. Memory covers the entire worker, including Python, inputs, imported modules and warm-up.
- Short messages uses 120 records from the existing six sources. Six panels takes every 21st record starting at index zero within each source, for 754 documents. The remaining cases use synthetic data. The dense case uses overlapping terms, the email list contains 2,000 addresses, and the final row measures restoration and summaries on 300 prepared results.
- Both engines verified identical masked strings, result metadata, summaries and restoration across the benchmark workloads. Separate checks compared the candidate with RC4 and the portable fallback on 15,752 documents and 8,000 generated inputs. Matching a previous release preserves its limitations. It does not establish how much sensitive information the rules can find.
- The wheel is 56,808 bytes, up from 54,274 bytes. The standalone command is 49,921 bytes. Neither requires additional dependencies compared with RC4. Timing excludes installation, model inference, first import and network latency. Small differences can be noise.

### Repeat the comparison

Use two trusted wheel files and a Python 3.12 environment with `numpy`, `pyarrow`, `psutil`, `google-re2` and `ahocorasick-rs`. The script imports code from each wheel. See the [individual trials, dependency versions and package digests](candidate-0.3.0rc5.json). Choose an available CPU or omit `--cpu` on platforms without processor affinity. The first run needs the pinned datasets described below.

```sh
python benchmarks/variants.py --cpu 4 --wheels dist/rc4-verification/veilspan-0.3.0rc4-py3-none-any.whl dist/veilspan-0.3.0rc5-py3-none-any.whl
python benchmarks/variants.py --cpu 4 --portable --wheels dist/rc4-verification/veilspan-0.3.0rc4-py3-none-any.whl dist/veilspan-0.3.0rc5-py3-none-any.whl
```

## Asyncio

**Batching matters more than switching to async.** For a continuous stream, batches of 100 retained 96% of inline throughput while the event loop continued to run other tasks. For a low-volume feed, a batch size of one avoids waiting for the batch to fill.

| RC4, 5,000 records per run | Records/s | Longest timer gap | CPU per run | Peak RAM |
| --- | ---: | ---: | ---: | ---: |
| Synchronous loop, batch of 100 | 32,299 | 154.80 ms | 156 ms | 31.55 MiB |
| Async, one record | 7,427 | 2.31 ms | 766 ms | 31.51 MiB |
| Async, batch of 32 | 27,345 | 3.01 ms | 188 ms | 31.65 MiB |
| Async, batch of 100 | 31,115 | 4.82 ms | 156 ms | 31.75 MiB |

Each mode ran in a separate Windows process on CPython 3.14.3. We warmed up with 200 records and took the median of five runs. The timer requested a callback every 2 ms. We recorded the longest gap within each run, including the edges. The inline stream completed before the loop could service even one callback. Timer gaps measure event-loop responsiveness across a stream. They cannot predict individual request latency.

We used four synthetic record types with a shared 100-term dictionary. Timing includes input generation, detection, ordered consumption, output checks and restoration. Peak RAM is the process working set. CPU time has limited resolution on Windows. Changing hardware, workload or executor contention can change the results. [See all 20 trials](async-0.3.0rc4.json).

```sh
uv run --isolated --with psutil python benchmarks/async_behavior.py --records 5000 --rounds 5
```

The accuracy and HTTP studies below used RC3. RC4 shares those rules and adds the async interface. The HTTP benchmark includes the server and client. The asyncio benchmark runs entirely within Python.

## RC3 compared with RC2

The [RC3 measurements](candidate-0.3.0rc3.json) cover the general Structured rules on Windows x64 and CPython 3.12.10. We remeasured both candidates together. Compare columns within a run because machine load varied across runs.

| Measurement | RC2 | RC3 |
| --- | ---: | ---: |
| Precision, exact spans | 76.76% | 77.45% |
| Recall, exact spans | 45.38% | 47.81% |
| F1, exact spans | 57.04% | 59.12% |
| Sensitive characters left visible | 45.93% | 43.47% |
| Other characters masked | 1.026% | 1.037% |
| First redaction including import and setup | 62.07 ms | 63.80 ms |
| Warm reversible masking | 6,719 messages/s | 7,381 messages/s |
| CPU per 120 messages | 16.86 ms | 14.88 ms |
| Peak process working set | 21.76 MiB | 22.18 MiB |
| Weighted resource score out of 100 | 92.89 | 99.42 |

On the six development panels, RC3 matched 38,772 of 81,100 labeled spans exactly, up from 36,800. Native and portable outputs agreed on all 15,752 documents. We verified offsets, restoration and text-only output. Both candidates left all 100 synthetic clean controls unchanged. On 2,000 additional Nemotron documents, F1 increased from 51.35% to 52.45% and exact matches rose from 6,419 to 6,616. These examples come from the same source as part of the development set. They do not establish performance on other languages or production data.

To reproduce accuracy, install each candidate separately with `numpy` and `pyarrow`. Run `python benchmarks/candidate.py --additional` in the repository root. It uses the existing pinned datasets, excludes previous panel texts and starts at position 7,000 in the Nemotron candidate order. The report includes the selected row digest. Keep downloaded files private.

The first-call figure is the median of ten fresh processes opening a Python client, masking one email and closing it. Warm tests rotated RC2, RC3 and RC3 text-only in all six orders five times on logical CPU 4. Each timed trial repeated the same 120 short messages for at least 300 ms of process CPU time. The resource score compares only reversible modes. For each metric, multiply 100 by the best median divided by that candidate’s median. Weight wall time at 40%, CPU time at 30% and peak process memory at 30%. Accuracy is scored separately.

Text-only masking reached 7,287 messages/s in this test. Its advantage was memory on large outputs. For one document with 10,000 distinct emails, peak traced Python allocations fell from 4.03 MiB to 2.57 MiB. Streaming 10,000 independent email messages took 0.056 MiB of peak Python allocations versus 5.016 MiB when retaining the list. These figures exclude native memory. A separate run of `python benchmarks/load.py --records 100000 --workers 4` verified all outputs and restore mappings.

## HTTP endpoints

The [web examples](../examples/web/README.md) processed **50,000 timed requests** on Windows with Python 3.14.3. Each configuration handled five rounds of 2,000 requests over eight persistent HTTP connections to a single local process. We checked every response against expected masked text. Before timing, each server also rejected nine invalid or oversized inputs. See [versions and individual trials](web-0.3.0rc3.json).

| Framework and server | Requests/s | p50 | p95 | CPU ms/request | Peak process RAM |
| --- | ---: | ---: | ---: | ---: | ---: |
| FastAPI · Uvicorn | 1,626 | 4.72 ms | 5.96 ms | 0.66 | 59.86 MiB |
| Django ASGI · Uvicorn | 571 | 13.34 ms | 19.15 ms | 2.07 | 59.19 MiB |
| Django WSGI · Waitress | 970 | 4.33 ms | 25.46 ms | 0.98 | 53.90 MiB |
| Flask · Waitress | 1,954 | 3.72 ms | 6.07 ms | 0.63 | 50.32 MiB |
| Starlette · Uvicorn | 967 | 8.18 ms | 11.91 ms | 1.03 | 47.16 MiB |

Values are medians of per-round results. Latency includes the HTTP client, loopback, framework, parsing, redaction and response verification. CPU and peak working set cover the entire server process. Waitress ran four threads. Django used the same synchronous view under both servers. WSGI handled more requests per second in this run, with higher p95 latency. The four short synthetic inputs covered names, email, a phone, an IP, a labeled card and a clean message. There was no TLS, authentication, database, remote traffic or model inference. Results varied across rounds. Measure your own middleware, input sizes and deployment before planning capacity.

Run from a checkout with Python 3.12 or newer. The extra packages stay in an isolated environment.

```sh
uv run --isolated --with fastapi --with django --with flask --with starlette --with uvicorn --with waitress --with psutil python -m benchmarks.web --clients 8 --requests 2000 --rounds 5
```

## RC2 compared with RC1

The [RC2 measurements](candidate-0.3.0rc2.json) use Windows x64, CPython 3.12.10 and the general Structured rules. No model was timed.

| Measurement | RC1 | RC2 |
| --- | ---: | ---: |
| Import, open client, mask one email and close | 374.5 ms | 271.1 ms |
| Warm throughput | 3,226 messages/s | 3,310 messages/s |
| CPU time per 120 messages | 26.89 ms | 26.04 ms |
| Warm process peak working set | 21.71 MiB | 21.79 MiB |
| Exact span F1 | 55.87% | 57.04% |
| Other characters masked | 1.015% | 1.026% |

First-call values are medians from ten fresh processes per candidate with alternating order. Less common field and age expressions now compile on first use. For warm measurements we rotated RC1, RC2 and RC2 text-only through all six execution orders six times on one logical CPU. Each trial repeated the same 120 short messages for at least 300 ms of process CPU time. Wall time varied substantially. The small throughput difference may not carry over to other machines.

The RC2 text-only path used 2.57 MiB in peak traced Python allocations compared with 4.03 MiB for reversible masking on one document with 10,000 distinct email addresses. This measurement excludes the input string and native allocations. Both paths and the fallback agreed on masked output across all 15,752 development documents. RC2 matched 36,800 of 81,100 labeled spans exactly, up from 35,720. All 100 synthetic clean controls remained unchanged. These are regression checks, not an estimate of how many private values remain in your data.

## Engine comparison

The [0.3.0rc1 experiment](variants-0.3.0rc1.json) tested two rule scanners and four term matchers on Windows with CPython 3.12.10. The C++ scanner with Rust term matching scored 96.1 out of 100, followed by C++ with Zig at 93.8 and C++ with C at 91.1. These scores describe the tested implementations and machine. They do not rank the languages generally.

Each workload counted 25%. The inputs were 120 short messages from the existing benchmark, a 500-line synthetic log, 100 tickets with 1,000 reusable terms, and a Unicode document with 3,000 codes and overlapping terms. Only the latter two activate the dictionary. The C++ prefilter skips Unicode documents. Pooling the two workloads with no term matches by scanner reduces the gap between Rust and C to 0.8 points.

Each combination had a fresh process per workload and ran eight warm trials on logical CPU 4. We rotated the order and timed one process at a time. Each trial used at least three passes and 320 ms of process CPU time. We took medians of per-pass elapsed time, per-pass CPU time and peak process working set. Each metric scored 100 times the best median divided by that combination's median. The weights were 40% elapsed, 30% CPU and 30% memory. Timing excludes initialization and verification. All outputs, offsets and originals were checked for equality and restoration outside the timer.

The test uses a common iterator interface for native matchers. The release uses Rust offsets directly and adds windows for long inputs. The Zig experiment uses a shared library built with Zig 0.14.1 in ReleaseSafe mode. It is only loaded when you explicitly provide its path. The C and Zig matchers are benchmark-only.

To repeat the comparison, use a Python 3.12 environment with this checkout installed, `pyarrow`, `psutil` and `pyahocorasick`. Prepare the benchmark datasets as described below. Run `zig build-lib benchmarks/zig_terms.zig -dynamic -O ReleaseSafe --name zig_terms` in a clean checkout. On Windows, run `python benchmarks/variants.py --cpu 4 --zig ./zig_terms.dll` and redirect stdout to a new JSON file. Adjust the library filename for other platforms. Omit `--cpu` where process affinity is unavailable. Omit `--zig` for the six non-Zig combinations.

### RC1 accuracy on development data

The existing six English panels contain 15,752 documents and 81,100 labeled spans. Exact span F1 rose from 51.09% to 55.87%, precision from 75.52% to 76.39% and recall from 38.60% to 44.04% with the new rules. The share of sensitive characters left visible fell from 56.77% to 46.89%. Other characters masked rose from 0.90% to 1.02%. All 100 clean synthetic controls stayed unchanged. These are regression checks on data used during development. Measure your own false positives and misses before deploying.

## Native speed check

Run the normal installation and a clean Python fallback on the same machine. On Windows use `.cache/portable/Scripts/python.exe` in place of `.cache/portable/bin/python`.

```sh
uv run --isolated python benchmarks/native.py
uv venv .cache/portable
uv pip install --python .cache/portable --no-deps .
.cache/portable/bin/python benchmarks/native.py
```

The script checks that each synthetic document gets masked and restores in full. It also checks that text-only output matches reversible output. It reports median time for 12 warm passes per method, alternating the order. The custom term test reuses one options object. Timing excludes imports, index construction, restoration and model inference. These local checks are separate from the release leaderboard.

## Load and streaming memory checks

Run `uv run python benchmarks/load.py` for 100,000 synthetic records. Add `--workers 4` to exercise concurrent clients with shared custom terms. Set `--batch-size` to change buffering. The timer includes generating records and verifying the masked text and the restored original in order. This is a local rules test. It does not measure model throughput or server capacity.

The memory check also compares `redact_structured` with `redact_text` on one document containing 10,000 distinct email addresses. The input is constructed before tracing so the measurement includes only allocations made during redaction.

Run `uv run python benchmarks/streaming.py` from a development checkout. It compares collecting results with `redact_many` and consuming `iter_redact` in batches of 100. Both read 10,000 generated email records, verify the masked text and restore every record in order. The numbers measure peak traced Python allocations during each run. They exclude interpreter startup and native allocations. This check runs offline and leaves the release measurements below unchanged.

## Leaderboard

On 27 December 2026 (UTC), we installed the published [Veilspan 0.2.0 wheel](https://pypi.org/project/veilspan/0.2.0/) and the [0.1.0 baseline](https://pypi.org/project/veilspan/0.1.0/) in separate Python environments. All six configurations processed the same **15,752 English documents with 81,100 labeled values** from six sources. We timed each one through the return of masked text and checked repeated outputs across six passes.

| Rank | Configuration | Exact F1 | Precision | Recall | Fully masked | Exposed | Extra masking | Docs/s |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | Veilspan Balanced 0.2.0 | **59.74%** | 62.25% | 57.43% | 60.07% | 30.07% | 1.85% | 18.3 |
| 2 | Veilspan High Recall 0.2.0 | 52.47% | 43.76% | **65.50%** | **80.26%** | **14.92%** | 7.51% | 14.4 |
| 3 | Veilspan Structured 0.2.0 | 51.09% | **75.52%** | 38.60% | 40.20% | 56.77% | 0.90% | **1,596.2** |
| 4 | Veilspan 0.1.0 | 42.64% | 50.50% | 36.89% | 38.06% | 49.21% | 1.19% | 18.0 |
| 5 | Presidio + spaCy small | 41.85% | 36.48% | 49.07% | 62.01% | 32.58% | 7.11% | 24.7 |
| 6 | scrubadub 2.0.1 | 18.82% | 68.28% | 10.91% | 12.67% | 79.71% | **0.78%** | 1,110.9 |

Ranks use exact F1 pooled across all six datasets. Bold marks the best measured value in each column. Higher is better for F1, precision, recall, fully masked values and speed. Lower is better for exposed characters and extra masking.

Balanced led exact F1 by 17.11 percentage points over Veilspan 0.1.0 (paired 95% bootstrap interval 16.74 to 17.49 points). High Recall left the fewest labeled characters visible. Even so, it missed at least one sensitive character in 7,970 of 14,320 documents with target labels. This includes spaces.

These are regression results on known data. We used the same records while developing the rules. They can help you choose what to test, but they cannot establish performance on your own data.

### Why Structured and Balanced differ

Structured applies Python rules for patterns such as email addresses and labeled IDs. Balanced runs those rules while a local Desert Ant model checks context, including names in prose. It waits for the model and merges both sets of detections before masking. High Recall also runs Microsoft Presidio with the small English spaCy model.

On the full study, Structured handled 87.2× as many documents per second as Balanced. Balanced matched 15,267 more labeled values exactly. It exposed 30.07% of sensitive characters, compared with 56.77% for Structured. See [the same sentence in all three modes](https://sanketpatel32.github.io/veilspan/benchmarks/#modes).

### Results by dataset

The table shows exact F1. Select a dataset to compare masking and speed alongside accuracy. The datasets differ in subject matter, length and annotation policy. Nemotron contributes 42,739 of the 81,100 labels.

| Dataset | Docs | Labels | 0.1.0 | Balanced | High Recall | Structured | Presidio | scrubadub |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [Gretel](https://sanketpatel32.github.io/veilspan/benchmarks/?dataset=gretel&sample=expanded) | 2,000 | 8,614 | 49.64% | **73.78%** | 65.35% | 64.60% | 49.87% | 24.08% |
| [Nemotron](https://sanketpatel32.github.io/veilspan/benchmarks/?dataset=nemotron&sample=expanded) | 5,000 | 42,739 | 56.85% | **69.49%** | 60.01% | 46.48% | 52.33% | 18.86% |
| [Gretel Finance](https://sanketpatel32.github.io/veilspan/benchmarks/?dataset=finance&sample=expanded) | 2,891 | 12,853 | 13.78% | 28.37% | 24.22% | **30.71%** | 19.86% | 6.39% |
| [Ylemis India](https://sanketpatel32.github.io/veilspan/benchmarks/?dataset=ylemis&sample=expanded) | 3,655 | 14,858 | 37.53% | 63.29% | **75.71%** | 73.55% | 49.57% | 28.13% |
| [Mozilla Chat](https://sanketpatel32.github.io/veilspan/benchmarks/?dataset=mozilla&sample=expanded) | 1,895 | 1,016 | 34.87% | **52.37%** | 48.62% | 48.50% | 41.94% | 6.50% |
| [Tamarillo Agent](https://sanketpatel32.github.io/veilspan/benchmarks/?dataset=tamarillo&sample=expanded) | 311 | 1,020 | 14.12% | 46.42% | 37.75% | **53.32%** | 20.44% | 10.47% |

### Speed after warm-up

We timed the Python call that returns masked text. For Presidio this includes the anonymizer. For scrubadub it includes `Scrubber.clean`. The range includes all six pass rates. Median, P95 and P99 are per-document times pooled across the passes. First result includes imports and initialization with cached models. Memory is a resident snapshot, including child processes.

| Configuration | Docs/s | Range/s | Chars/s | Median ms | P95 ms | P99 ms | First ms | MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Structured | 1,596.2 | 1,463.9–2,087.7 | 1,019,045 | 0.334 | 1.972 | 3.006 | 143.0 | 37.6 |
| scrubadub | 1,110.9 | 711.6–1,369.7 | 709,256 | 0.554 | 2.848 | 6.576 | 6,363.8 | 160.4 |
| Presidio | 24.7 | 22.5–37.4 | 15,786 | 24.841 | 106.174 | 160.816 | 3,652.7 | 160.4 |
| Balanced | 18.3 | 8.7–39.8 | 11,692 | 29.995 | 175.573 | 424.050 | 251.0 | 93.1 |
| 0.1.0 | 18.0 | 14.7–30.6 | 11,499 | 33.049 | 154.408 | 328.892 | 232.3 | 92.4 |
| High Recall | 14.4 | 9.8–31.7 | 9,163 | 41.695 | 211.694 | 465.116 | 5,145.1 | 214.4 |

Timings come from one Windows PC. Background activity, thermals and document length affect the results. We saw substantial variation on some workloads. The widest relative range was for Balanced on Gretel Finance, at 3.8–21.6 documents/s. Across all six datasets, Balanced processed 8.7–39.8 documents/s. Treat small speed differences as inconclusive.

### Throughput in each pass

We saw a large spread in the first three passes, so we added three more and retained every pass. We ran one configuration at a time. Each occupied every position in the order once. The table shows documents per second for the same 15,752 documents each time.

| Configuration | Pass 1 | Pass 2 | Pass 3 | Pass 4 | Pass 5 | Pass 6 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Structured | 1,717.7 | 2,087.7 | 1,644.9 | 1,547.5 | 1,477.9 | 1,463.9 |
| scrubadub | 1,369.7 | 1,328.6 | 1,027.7 | 1,052.5 | 1,169.4 | 711.6 |
| Presidio | 25.4 | 26.6 | 37.4 | 24.1 | 22.5 | 22.8 |
| Balanced | 8.7 | 17.6 | 39.8 | 36.5 | 19.0 | 17.6 |
| 0.1.0 | 14.7 | 15.9 | 30.6 | 15.0 | 20.1 | 20.3 |
| High Recall | 15.5 | 15.0 | 31.7 | 11.1 | 13.7 | 9.8 |

Use the ranges when comparing close results. The [short-message test](#short-message-speed) uses shorter inputs. The [historical preview study](#preview-retest) timed only detection positions for two competitors. Comparing rates across those studies would mix different workloads or operations.

### Matching quality and unnecessary masking

Full, partial and missed counts refer to the 81,100 labeled values. Documents with misses use the 14,320 documents with target labels. The next column counts flags in 1,432 documents without target labels, which can include unannotated personal information. The final column counts flags in 100 separate control messages made from 20 software templates.

| Configuration | F1, 95% interval | Full | Partial | Missed | Docs with misses | Flagged without labels | Clean controls flagged |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Balanced | 59.32%–60.16% | 48,715 | 8,497 | 23,888 | 84.71% | 874 | 24 |
| High Recall | 52.08%–52.84% | 65,090 | 5,600 | 10,410 | 55.66% | 1,294 | 58 |
| Structured | 50.63%–51.56% | 32,603 | 2,179 | 46,318 | 93.85% | 417 | 0 |
| 0.1.0 | 42.20%–43.06% | 30,864 | 11,102 | 39,134 | 96.03% | 617 | 24 |
| Presidio | 41.47%–42.24% | 50,291 | 9,901 | 20,908 | 85.43% | 1,206 | 48 |
| scrubadub | 18.44%–19.21% | 10,276 | 679 | 70,145 | 99.59% | 148 | 0 |

### Where to check the output

These are the two most frequently missed data types for Balanced on each dataset. Each cell counts labels left partly or fully visible. Follow the links to compare every tool on the same field.

| Dataset | Most missed | Next most missed |
| --- | --- | --- |
| Gretel | [name](https://sanketpatel32.github.io/veilspan/benchmarks/?dataset=gretel&metric=full_recall&type=name#charts) (345 of 385) | [medical record number](https://sanketpatel32.github.io/veilspan/benchmarks/?dataset=gretel&metric=full_recall&type=medical_record_number#charts) (228 of 1,105) |
| Nemotron | [occupation](https://sanketpatel32.github.io/veilspan/benchmarks/?dataset=nemotron&metric=full_recall&type=occupation#charts) (1,910 of 1,921) | [company name](https://sanketpatel32.github.io/veilspan/benchmarks/?dataset=nemotron&metric=full_recall&type=company_name#charts) (1,620 of 2,533) |
| Gretel Finance | [company](https://sanketpatel32.github.io/veilspan/benchmarks/?dataset=finance&metric=full_recall&type=company#charts) (3,198 of 3,476) | [name](https://sanketpatel32.github.io/veilspan/benchmarks/?dataset=finance&metric=full_recall&type=name#charts) (2,783 of 3,489) |
| Ylemis India | [name](https://sanketpatel32.github.io/veilspan/benchmarks/?dataset=ylemis&metric=full_recall&type=name#charts) (3,344 of 3,647) | [organization](https://sanketpatel32.github.io/veilspan/benchmarks/?dataset=ylemis&metric=full_recall&type=organization#charts) (935 of 946) |
| Mozilla Chat | [name](https://sanketpatel32.github.io/veilspan/benchmarks/?dataset=mozilla&metric=full_recall&type=name#charts) (94 of 241) | [date of birth](https://sanketpatel32.github.io/veilspan/benchmarks/?dataset=mozilla&metric=full_recall&type=date_of_birth#charts) (74 of 325) |
| Tamarillo Agent | [name](https://sanketpatel32.github.io/veilspan/benchmarks/?dataset=tamarillo&metric=full_recall&type=name#charts) (217 of 237) | [username](https://sanketpatel32.github.io/veilspan/benchmarks/?dataset=tamarillo&metric=full_recall&type=username#charts) (26 of 81) |

Use a dedicated scanner for secrets and review redacted output. Detector positions can differ from what a tool ultimately replaces, especially when an anonymizer merges adjacent detections.

## Short message speed

The [short-message comparison](https://sanketpatel32.github.io/veilspan/benchmarks/?sample=short) uses the same released packages on 120 distinct messages with 431 labeled values. Structured processed 2.07× as many messages per second as scrubadub. Balanced matched 51 more values exactly than Structured. High Recall matched 91 more. Download the [CSV](short-text.csv) or [JSON](short-text.json).

| Configuration | Messages/s | Range/s | Median ms | P95 ms | Exact matches | Precision | Recall | Exact F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Veilspan Structured 0.2.0 | **5,960.0** | 5,858.9–6,144.9 | 0.133 | 0.412 | 219 | **71.34%** | 50.81% | 59.35% |
| scrubadub 2.0.1 | 2,881.8 | 2,474.6–3,043.8 | 0.203 | 1.368 | 47 | 71.21% | 10.90% | 18.91% |
| Presidio + spaCy small | 101.1 | 90.6–113.0 | 8.631 | 20.588 | 209 | 32.06% | 48.49% | 38.60% |
| Veilspan 0.1.0 | 73.8 | 72.9–75.5 | 12.458 | 21.703 | 136 | 39.08% | 31.55% | 34.92% |
| Veilspan Balanced 0.2.0 | 73.4 | 72.4–74.4 | 12.097 | 22.198 | 270 | 57.08% | 62.65% | **59.73%** |
| Veilspan High Recall 0.2.0 | 49.8 | 47.7–50.0 | 18.260 | 39.205 | 310 | 42.88% | **71.93%** | 53.73% |

### What we timed

- **Messages.** We took the first 20 eligible messages in file order from each of the [six pinned sources](#datasets-and-attribution). We accepted 40–600 characters, used the same source-specific annotation and language checks as the corpus loaders, skipped invalid annotations and duplicate texts, and interleaved the six sources. The 120 distinct messages totaled 33,026 characters (275 on average). Some records can overlap earlier studies and development data.
- **Python calls.** Veilspan returned `redacted_text`. [Microsoft Presidio Analyzer](https://github.com/microsoft/presidio) with spaCy small passed its detections to [Presidio Anonymizer](https://pypi.org/project/presidio-anonymizer/2.2.366/) and returned `.text`. Both components used 2.2.366. [scrubadub](https://scrubadub.readthedocs.io/en/stable/) 2.0.1 used its default `Scrubber.clean`. All tools used local inference. Veilspan also created a reversible mapping.
- **Timing.** Each tool ran in an isolated process. We reused the same client after 12 warm-up calls for three sequential passes. The 360 timings per tool exclude scoring, restoration, setup and browser overhead. We checked non-empty, repeatable output and scored detector positions separately. See [the runner](short_text.py) and [reproduction steps](#reproduce).

## Balanced batches

The [CSV example](../examples/batch_csv.py) keeps one Balanced client open for an entire file. On the same 120 distinct messages, creating a client for each row took 9.06 seconds. Opening one client for the file took **1.82 seconds** (4.98× as many messages per second). Every output row matched the sequential reference.

Both tests include startup with cached model files, in-memory CSV processing, and shutdown. Input assembly and verification are outside the timer. We alternated the order and used the median of three trials. The example reads 100 rows per batch and never reuses results across batches. The gain comes from avoiding repeated startup. For a distinct message in prose, Balanced still needs the full model call.

### Standalone fields

The [example’s field helper](../examples/batch_csv.py) skips a model call only when one rule covers the entire input. For example, a single email address can qualify. In 0.2.0 that rule wins any overlapping detection. When a rule covers just part of the text, the model still receives the entire record. Use the regular batch API for prose to avoid an extra rules pass.

We passed each of the 431 labeled values from the short messages as a **separate field**, giving 399 distinct strings. On this batch we avoided 146 model calls (36.6%) and processed 1.67× as many fields per second. The results were identical, including labels, offsets, confidence, source and restore mappings.

| Standalone values | Model calls | Batch ms | Values/s |
| --- | ---: | ---: | ---: |
| Balanced | 399 | 3,356.1 | 128.4 |
| CSV field shortcut | 253 | 2,006.8 | 214.8 |

Both paths used one warm client with the same inputs in the same order. We alternated which path ran first and report median duration over four runs. This isolates the cost of processing standalone fields. Removing context from a message can change detections, so keep messages intact. The single-document leaderboard uses the unmodified published package throughout.

### Multiple warm clients

Each client owns a separate model. One warm client was fastest here and used the least memory.

| Warm Balanced clients | Batch ms | Messages/s | Speedup | Model processes, MiB |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 1,637.9 | 73.3 | 1.00× | 56.9 |
| 2 | 2,022.9 | 59.3 | 0.81× | 112.1 |
| 4 | 3,283.2 | 36.6 | 0.50× | 216.7 |

We compared one warm client using `redact_many` with [two and four concurrent clients](../examples/parallel_batch.py) using the same 120 distinct messages. Each setting had 12 warm-up messages and three trials in rotating order. We measured total batch time and checked that every result, including labels, offsets and restoration data, matched sequential Balanced. Speedup is the ratio of median elapsed times. Memory is the median sum of child-process RSS after warm-up. Shared pages can count twice.

In a separate diagnostic, the client spent 97.4% of one sequential batch waiting for CLI communication to finish. That time includes model work and communication. It excludes local work that overlapped the model call. See [the measurement code](parallel.py) and [individual trials](parallel-v0.2.0.json).

## Repeated records

When messages repeat, one client can already avoid duplicate work inside `redact_many`. We compared a batch with individual calls on the first 100, 50 or 25 Gretel records, repeated to reach 100 messages. We alternated the order, checked identical results and used the median of six runs for each workload. [Batch results](batch-v0.2.0.json)

| Unique inputs | Repeats | Individual calls, ms | Batch, ms | Speedup |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 0 | 1,219.9 | 1,254.5 | 0.97× |
| 50 | 50 | 1,479.6 | 716.3 | 2.07× |
| 25 | 75 | 1,347.6 | 372.8 | 3.62× |

## Earlier leaderboard

We reran the [two-dataset holdout](https://sanketpatel32.github.io/veilspan/benchmarks/?sample=heldout) on the published packages. These 2,000 documents with 12,777 labels were held out in the original comparison. We repeated the two-dataset study three times. These records are separate from the six-dataset leaderboard. [Raw results](results-v0.2.0.json)

| Rank | Configuration | Exact F1 | Precision | Recall | Fully masked | Exposed | Extra masking | Docs/s |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | Veilspan Balanced 0.2.0 | **71.27%** | 83.18% | 62.35% | 65.91% | 29.45% | 0.50% | 50.0 |
| 2 | Veilspan High Recall 0.2.0 | 61.82% | 58.84% | **65.12%** | **81.08%** | **16.12%** | 4.58% | 35.4 |
| 3 | Veilspan 0.1.0 | 55.14% | 80.10% | 42.04% | 43.23% | 48.50% | 0.24% | 52.3 |
| 4 | Veilspan Structured 0.2.0 | 53.14% | **84.83%** | 38.69% | 41.28% | 59.10% | 0.29% | **3,706.3** |
| 5 | Presidio + spaCy small | 51.74% | 51.22% | 52.27% | 65.99% | 27.50% | 4.42% | 57.9 |
| 6 | scrubadub 2.0.1 | 20.69% | 79.21% | 11.90% | 14.07% | 75.68% | **0.15%** | 3,072.5 |

## Held-out documents

Each dataset contributes 1,000 documents. Full coverage counts values with every sensitive character masked. The direct identifiers column measures coverage for a [specified set of labels](corpus.py).

| Dataset | Configuration | Full coverage | Direct identifiers | Docs with misses | Exposed chars | Extra masking |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Gretel | 0.1.0 | 39.8% | 40.9% | 96.9% | 55.5% | 0.59% |
| Gretel | Balanced | 72.6% | 77.9% | 67.4% | 24.2% | 1.81% |
| Gretel | High Recall | 85.6% | 89.2% | 43.3% | 9.4% | 9.03% |
| Gretel | Structured | 54.9% | 59.7% | 86.2% | 42.0% | 1.38% |
| Gretel | Presidio | 64.7% | 65.5% | 80.6% | 25.1% | 8.66% |
| Gretel | scrubadub | 14.3% | 17.3% | 99.5% | 82.7% | 0.26% |
| Nemotron | 0.1.0 | 44.9% | 75.0% | 98.3% | 45.1% | 0.18% |
| Nemotron | Balanced | 62.6% | 90.9% | 90.4% | 31.9% | 0.24% |
| Nemotron | High Recall | 78.8% | 98.0% | 73.1% | 19.3% | 3.72% |
| Nemotron | Structured | 34.5% | 52.5% | 98.7% | 67.2% | 0.08% |
| Nemotron | Presidio | 66.6% | 79.5% | 90.5% | 28.7% | 3.60% |
| Nemotron | scrubadub | 14.0% | 22.2% | 100.0% | 72.3% | 0.13% |

### Exact spans and missed values

| Dataset | Configuration | Precision | Recall | F1 | Fully covered | Partly covered | Entirely missed |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Gretel | 0.1.0 | 74.1% | 38.6% | 50.7% | 1,687 | 267 | 2,288 |
| Gretel | Balanced | 78.6% | 69.2% | 73.6% | 3,079 | 290 | 873 |
| Gretel | High Recall | 57.2% | 72.7% | 64.0% | 3,631 | 388 | 223 |
| Gretel | Structured | 83.9% | 52.4% | 64.5% | 2,329 | 133 | 1,780 |
| Gretel | Presidio | 45.3% | 53.6% | 49.1% | 2,744 | 819 | 679 |
| Gretel | scrubadub | 91.8% | 13.7% | 23.9% | 605 | 26 | 3,611 |
| Nemotron | 0.1.0 | 83.1% | 43.7% | 57.3% | 3,836 | 340 | 4,359 |
| Nemotron | Balanced | 86.1% | 59.0% | 70.0% | 5,342 | 325 | 2,868 |
| Nemotron | High Recall | 59.8% | 61.4% | 60.6% | 6,729 | 280 | 1,526 |
| Nemotron | Structured | 85.6% | 31.9% | 46.4% | 2,945 | 209 | 5,381 |
| Nemotron | Presidio | 54.9% | 51.6% | 53.2% | 5,687 | 554 | 2,294 |
| Nemotron | scrubadub | 73.0% | 11.0% | 19.1% | 1,193 | 89 | 7,253 |

### Selected data types

Counts show fully covered values, including internal whitespace. Small groups can be unstable.

| Dataset | Data type | Labeled | 0.1.0 | Balanced | High Recall | Structured | Presidio | scrubadub |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Gretel | email | 229 | 229 | 229 | 229 | 229 | 229 | 229 |
| Gretel | first name | 233 | 216 | 219 | 232 | 62 | 180 | 0 |
| Gretel | phone number | 187 | 160 | 176 | 187 | 120 | 154 | 66 |
| Gretel | medical record number | 499 | 2 | 412 | 498 | 410 | 255 | 0 |
| Gretel | employee id | 198 | 2 | 85 | 153 | 83 | 100 | 0 |
| Gretel | customer id | 195 | 0 | 93 | 119 | 93 | 43 | 0 |
| Gretel | date of birth | 448 | 4 | 448 | 448 | 448 | 448 | 0 |
| Gretel | street address | 177 | 1 | 77 | 77 | 75 | 0 | 0 |
| Gretel | account number | 31 | 29 | 29 | 29 | 1 | 11 | 0 |
| Nemotron | email | 426 | 426 | 426 | 426 | 426 | 425 | 396 |
| Nemotron | first name | 783 | 718 | 721 | 773 | 188 | 666 | 0 |
| Nemotron | phone number | 219 | 219 | 219 | 219 | 219 | 219 | 217 |
| Nemotron | medical record number | 141 | 55 | 127 | 140 | 118 | 106 | 1 |
| Nemotron | employee id | 93 | 44 | 85 | 89 | 68 | 42 | 0 |
| Nemotron | customer id | 196 | 79 | 176 | 185 | 164 | 128 | 25 |
| Nemotron | date of birth | 138 | 1 | 138 | 138 | 138 | 138 | 0 |
| Nemotron | street address | 189 | 6 | 172 | 174 | 164 | 2 | 0 |
| Nemotron | account number | 207 | 156 | 156 | 191 | 8 | 146 | 7 |
| Nemotron | occupation | 406 | 3 | 3 | 33 | 0 | 30 | 0 |

### Warm performance

| Dataset | Configuration | Median ms | P95 ms | P99 ms | Docs/s | Chars/s |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Gretel | 0.1.0 | 11.571 | 19.459 | 28.288 | 81.8 | 17,673 |
| Gretel | Balanced | 13.754 | 27.438 | 41.504 | 74.8 | 16,165 |
| Gretel | High Recall | 17.410 | 33.790 | 47.175 | 54.4 | 11,756 |
| Gretel | Structured | 0.108 | 0.248 | 0.371 | 8,295.1 | 1,792,692 |
| Gretel | Presidio | 10.807 | 25.315 | 38.053 | 83.5 | 18,039 |
| Gretel | scrubadub | 0.247 | 0.687 | 1.089 | 4,001.0 | 864,673 |
| Nemotron | 0.1.0 | 21.479 | 56.268 | 75.427 | 38.2 | 36,166 |
| Nemotron | Balanced | 22.990 | 62.423 | 95.242 | 37.6 | 35,541 |
| Nemotron | High Recall | 33.526 | 92.149 | 125.589 | 26.0 | 24,590 |
| Nemotron | Structured | 0.313 | 1.143 | 1.807 | 2,386.3 | 2,257,245 |
| Nemotron | Presidio | 21.721 | 65.599 | 102.497 | 44.4 | 41,958 |
| Nemotron | scrubadub | 0.390 | 1.191 | 2.008 | 2,493.8 | 2,358,986 |

### Startup and control messages

| Configuration | First result, ms | Resident MiB | Clean messages flagged out of 100 |
| --- | ---: | ---: | ---: |
| 0.1.0 | 84.1 | 82.3 | 24 |
| Balanced | 141.8 | 83.5 | 24 |
| High Recall | 1,380.2 | 203.4 | 58 |
| Structured | 57.6 | 28.1 | 0 |
| Presidio | 1,307.7 | 151.5 | 48 |
| scrubadub | 1,423.3 | 150.1 | 0 |

## Industry profiles

We ran the released Balanced mode on documents containing the relevant fields, using the same text with the general and specialized settings. Healthcare counts medical record and health plan numbers. Finance counts account and routing numbers, card verification codes, PINs, SWIFT/BIC and tax IDs. Extra masking uses all unannotated characters in those documents. These synthetic examples do not establish suitability for clinical or financial use. [Profile results](profiles-v0.2.0.json)

| Dataset | Profile | Docs | Target values | General covered | Profile covered | Extra masking, general → profile |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Gretel | healthcare | 420 | 505 | 413 | 416 | 1.14% → 1.15% |
| Gretel | finance | 71 | 89 | 54 | 77 | 2.07% → 2.07% |
| Nemotron | healthcare | 158 | 233 | 153 | 207 | 0.24% → 0.24% |
| Nemotron | finance | 309 | 470 | 252 | 397 | 0.24% → 0.24% |

## Original sample rerun

These are the first 500 documents per dataset from the [initial comparison](https://sanketpatel32.github.io/veilspan/benchmarks/?sample=original). The raw F1 column preserves the historical span-counting convention.

| Dataset | Configuration | Full coverage | F1 | Raw F1 | Extra masking | Median ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Gretel | 0.1.0 | 38.8% | 50.3% | 50.3% | 0.66% | 12.384 |
| Gretel | Balanced | 72.9% | 74.9% | 74.9% | 1.85% | 12.624 |
| Gretel | High Recall | 86.9% | 64.2% | 64.2% | 9.05% | 16.960 |
| Gretel | Structured | 54.0% | 64.7% | 64.7% | 1.40% | 0.110 |
| Gretel | Presidio | 64.7% | 47.7% | 46.2% | 8.63% | 12.461 |
| Gretel | scrubadub | 13.0% | 22.0% | 22.0% | 0.31% | 0.225 |
| Nemotron | 0.1.0 | 44.0% | 55.6% | 55.6% | 0.24% | 20.732 |
| Nemotron | Balanced | 61.2% | 68.8% | 68.8% | 0.33% | 22.308 |
| Nemotron | High Recall | 77.4% | 60.9% | 60.9% | 3.83% | 32.478 |
| Nemotron | Structured | 32.4% | 44.8% | 44.8% | 0.10% | 0.293 |
| Nemotron | Presidio | 66.3% | 54.3% | 52.2% | 3.61% | 20.564 |
| Nemotron | scrubadub | 12.3% | 17.4% | 17.4% | 0.13% | 0.369 |

## Preview retest

The [archived comparison](https://sanketpatel32.github.io/veilspan/benchmarks/?sample=retest), [CSV](results-retest-v0.2.0.csv) and [JSON](results-retest-v0.2.0.json) preserve the pre-release accuracy retest. That run reused older baselines. The [release tag](https://github.com/sanketpatel32/veilspan/tree/v0.2.0/benchmarks) preserves all earlier files and descriptions. The [original 0.1.0 report](results.json) remains unchanged. The leaderboard at the top of this page reruns all six configurations.

## Reading the numbers

- **Exact matching** scores half-open Python character offsets, ignoring category names. Duplicate detections count once. We merge overlaps transitively for every detector, retaining adjacent spans. This treats two detections that overlap as one mask. The raw metric in the JSON also scores the original boundaries. Micro precision divides exact matches by predicted spans, recall divides by annotated spans and F1 is their harmonic mean.
- **Coverage** counts the share of sensitive values with every character covered by the union of predicted spans, including whitespace. A partial match leaves some characters visible. A miss has no detected overlap. One large mask can cover multiple values yet earn no exact matches.
- **Direct identifiers** reports coverage for a fixed subset of 18 annotation types covering names, contact details, addresses, birth dates and identifiers. See [the fixed list](corpus.py) and the JSON. It is a diagnostic subset, not a compliance standard.
- **Documents with misses** divides documents with any exposed annotated character by documents containing annotations. **Exposed characters** measures the share of annotated characters left visible. **Extra masking** measures the share of unannotated characters flagged. Annotations can be incomplete.
- **Uncertainty** uses 2,000 paired bootstrap samples of documents with seed 20261226. For expanded exact F1, each draw preserves the document count of each dataset and scores the same sampled documents for every detector. We recompute micro F1 and its difference from v0.1.0, then report the 2.5th and 97.5th percentiles. We also bootstrap the change in full coverage separately for each dataset. These intervals describe sampling variation within the fixed mix. They do not account for domain shifts, synthetic templates or annotation errors.
- **Timing** uses a fresh interpreter per tool per pass. We rotate execution order and warm up each dataset with ten calls. We time one string in to one masked string out. We pool all single-document latencies for median and nearest-rank P95 and P99. Throughput is the median of the per-pass rates, each computed from total timed duration. For six passes this averages the two middle rates. Dataset I/O, offset extraction for scoring, restoration and model downloads are excluded. The short-message and parallel checks have their own warm-up protocols above.
- **Integrity** requires identical masked strings and detector positions across runs. Veilspan must restore the original and every offset must select its recorded value. We score Presidio’s analyzer positions before anonymizer post-processing. For scrubadub we obtain the positions separately with `iter_filth`. Only aggregate results are published.

## Datasets and attribution

- [Gretel PII Masking EN v1](https://huggingface.co/datasets/gretelai/gretel-pii-masking-en-v1/tree/e06eb1499ca8d54470f085021cd8e54f9efac7fd), Gretel, [Apache-2.0](https://www.apache.org/licenses/LICENSE-2.0). Each annotated literal must appear exactly once. For labels with multiple types we use the first.
- [Nemotron-PII](https://huggingface.co/datasets/nvidia/Nemotron-PII/tree/b70ffaf5ff39e079776134c5bf4381f00a9fd1ed), NVIDIA Corporation, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We use supplied offsets and verify each annotation after case folding and string conversion. We use the first row per eligible UID because the source contains repeated IDs.
- [Gretel synthetic financial documents](https://huggingface.co/datasets/gretelai/synthetic_pii_finance_multilingual/tree/7b844d16738527a04264f50214cb426a4cea0897), Gretel, [Apache-2.0](https://www.apache.org/licenses/LICENSE-2.0). We use all 2,891 English test records and their provided spans. The data includes company names. We retain overlapping annotations in 88 documents. Because predictions are merged, a detector cannot match both boundaries of every overlapping label.
- [Ylemis India-PII Benchmark](https://huggingface.co/datasets/Pranshurs/ylemis-india-pii-benchmark/tree/dafb239bab71cd336549de70d3328afc5a1cb652), Pranshurs / Ylemis, [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). We select only `en-IN` and keep the first copy of each text, removing 1,072 duplicates. The resulting slice emphasizes Indian names, address formats and IDs. It cannot be compared directly with the publisher’s full multilingual leaderboard.
- [Smart Window PII Guard](https://huggingface.co/datasets/Mozilla/smart-pii-redactor-data/tree/13c869fa4e7cdfdb97fb89953d58952240472096), Mozilla, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We select English messages marked `project-generated` in the test split. We exclude borrowed examples and 40 messages with `IGNORE` spans. We score the six replacement labels, leaving the publisher’s keep labels outside the targets. This slice includes hand-written and adversarial examples.
- [Agent PII & Developer Secrets](https://huggingface.co/datasets/Tamarillo/agent-pii-secrets-2026/tree/6aff3d2484475f14b6cbb633308b083153d1a5e4), Tamarillo, [Apache-2.0](https://www.apache.org/licenses/LICENSE-2.0). We take the English subset of the Phi-4 out-of-distribution test split. The slice includes synthetic credentials, agent inputs, clinical referrals and hard negatives. These general-purpose detectors do not replace a dedicated secrets scanner.

We verify each pinned file’s SHA-256 checksum. For Gretel and Nemotron, the first 500 records per corpus form the original sample. We reserve the first 1,000 rows and their IDs and texts for earlier experiments, then order the remaining distinct IDs by a deterministic hash. The first 1,000 in that order informed earlier changes to address and form recognition. The next 1,000 form the earlier holdout. The expanded test takes the next 2,000 Gretel and 5,000 Nemotron records, plus the four additional sources above.

We checked that none of the 15,752 texts are exact duplicates of one another or of the reserved texts. Similar templates and related language can still recur. These same records were used in development. The release was fixed before the rerun. No records were selected by detector output. The [loader](expanded.py) normalizes some category names for the field breakdown. Exact matching uses offsets only. The JSON records selection digests, exclusions and aggregate measurements. We publish no source records, mappings or per-document predictions.

## Reproduce

We used Python 3.12.10 on Windows x64 with an Intel Core i7-12650H. The installed Veilspan modules and package metadata must match the [wheel shipped to the playground](../try/vendor/veilspan-0.2.0-py3-none-any.whl), SHA-256 `135027eba7121e106e42543eb74387bc9ae148caf14dda34646874434d57f1e0`. We checked both Veilspan wheel downloads against PyPI.

The [official Desert Ant CLI 1.4.0](https://github.com/Desert-Ant-Labs/desert-ant-cli/releases/tag/v1.4.0) ran core 7.1.1 with Redact v0.4.3 and the default 0.6 threshold. Model-backed detection is powered by [Desert Ant Labs](https://desertant.com). See [license and attribution](../README.md#license-and-attribution). We used Microsoft Presidio Analyzer and Anonymizer 2.2.366, spaCy 3.8.21, en_core_web_sm 3.8.0 and scrubadub 2.0.1.

From the repository root, use [uv](https://docs.astral.sh/uv/) and put the official CLI on PATH or set `VEILSPAN_CLI`. On Windows replace `bin/python` with `Scripts/python.exe`. The first run needs the pinned datasets and model files. The scripts store dataset files under `.cache/`. Run the timing checks one at a time.

```sh
uv venv .cache/v01 --python 3.12
uv pip install --python .cache/v01/bin/python veilspan==0.1.0 psutil==7.1.3
uv venv .cache/eval --python 3.12
uv pip install --python .cache/eval/bin/python -r benchmarks/requirements.txt pytest veilspan==0.2.0
.cache/eval/bin/python -m veilspan setup --high-recall

.cache/eval/bin/python -I benchmarks/short_text.py --baseline .cache/v01/bin/python --output benchmarks/short-text
.cache/eval/bin/python benchmarks/compare.py --baseline-python .cache/v01/bin/python --expanded
.cache/eval/bin/python benchmarks/summary.py
.cache/eval/bin/python benchmarks/compare.py --baseline-python .cache/v01/bin/python
.cache/eval/bin/python benchmarks/batch.py
.cache/eval/bin/python benchmarks/profiles.py
.cache/eval/bin/python benchmarks/parallel.py
.cache/eval/bin/python benchmarks/age_check.py
```

Add `--smoke` to either comparison command to use 30 records per dataset without writing a report. The full scripts replace the corresponding reports. The [42-row CSV](results-expanded-v0.2.0.csv) contains rates as fractions. The [JSON](results-expanded-v0.2.0.json) includes file hashes, row-selection digests, package versions, timings and uncertainty estimates. Check the published snapshot with `.cache/eval/bin/python -m pytest benchmarks` and `node --test benchmarks/leaderboard.test.cjs benchmarks/playground.test.cjs`. Timing changes require updating the displayed figures.
