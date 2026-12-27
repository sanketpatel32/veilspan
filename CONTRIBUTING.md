# Contributing to Veilspan

A small example of a missed or over-masked value is useful on its own. Replace every name, identifier, token and host with invented data **before** opening an issue or committing a test. For potential disclosure bugs, follow the [security policy](SECURITY.md).

## Run a checkout

Use Python 3.10 or newer and [uv](https://docs.astral.sh/uv/). From the repository root, run these commands.

```sh
uv sync
uv run veilspan setup --backend python
uv run python -m pytest -q tests benchmarks/test_documentation.py
uv run ruff check src tests examples tools benchmarks
uv run ruff format --check src tests examples tools benchmarks
node --test benchmarks/leaderboard.test.cjs benchmarks/playground.test.cjs
```

The default checks need no model. To use pip instead, activate a virtual environment, run `python -m pip install -e . pytest ruff`, then omit `uv run`. For live integration tests, prepare the corresponding backend in the [reference](index.md#model-setup-and-troubleshooting) and set `VEILSPAN_LIVE=1` or `VEILSPAN_HIGH_RECALL=1`. Leave these unset on machines without the model.

## Add a detection rule

1. Add a failing test with a synthetic value and a similar input that should stay visible. Assert the exact label and boundaries. Verify that `result.restore(result.redacted_text)` recreates the original.
2. Put parsing beside the relevant detector in [src/veilspan](src/veilspan/). Return offsets into the original string. Keep label filtering, overlap resolution and numbering in the existing pipeline.
3. If a native prefilter gates the rule, include every valid trigger. Check the pure Python path, explicit labels, Unicode and an isolated ASCII case. [Context tests](tests/test_context.py) show the pattern.
4. Run the focused test, then the checks above. For performance changes, compare the same inputs and Python version with `uv run python benchmarks/native.py`. Report CPU, memory and misses alongside throughput. [Benchmark instructions](benchmarks/README.md) cover larger runs.

Keep raw corpora, predictions, local settings and model files out of commits. Document any change to output, public arguments or installation in the [reference](index.md) and [changelog](CHANGELOG.md). Include tests and remaining limitations in the pull request.

## Check a distribution

```sh
uv build
uv run python tools/build_portable.py
uv run python -m pytest -q tests/test_distribution.py
```

The distribution tests exercise the installed console entry point and build a temporary portable archive. For a release, use the [release checklist](RELEASING.md). Participation follows our [code of conduct](CODE_OF_CONDUCT.md).
