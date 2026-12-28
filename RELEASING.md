# Releasing Veilspan

Publishing a GitHub release triggers the [PyPI workflow](.github/workflows/publish.yml). Building packages locally does not publish them.

## Before tagging

1. Run the [contributor checks](CONTRIBUTING.md) and confirm the [test workflow](.github/workflows/test.yml) is green. It builds one wheel and tests it on Linux, macOS and Windows. To include the optional models on Linux and macOS, run **Test package** with `live_models` selected or include `[test models]` in the head commit message of a branch push. This downloads the external runtimes, then uses synthetic data. Record any skipped integrations.
2. Update `src/veilspan/_version.py`, the changelog, examples, reference and candidate links. Confirm which wheel the browser demo and each published benchmark actually use. Preserve historical results.
3. For detector changes, compare accuracy, extra masking, CPU, memory, throughput and download size against the previous build. Include a separate evaluation set and note where development data was reused.
4. Build from a clean checkout using `uv build` and `uv run python tools/build_portable.py`. Run `uvx twine check --strict dist/*.whl dist/*.tar.gz` in a POSIX shell with only the candidate distributions present. Inspect archive contents for the type marker, license, notices and absence of caches, credentials or model weights.
5. In fresh environments, install the wheel and source archive separately. Run `veilspan --version`, `veilspan setup --backend python`, the examples and a JSON Lines smoke test. Run the portable archive with `python -I -S`. Check downloads and setup behavior with and without native helpers.

## Publishing

Use a tag matching `v` followed by the exact package version. Mark candidates as prereleases. Review the change notes and deployment limitations before publishing the GitHub release. The release workflow runs the same platform matrix against the tag and validates the version. Only after those jobs pass does it send the tested wheel and source archive to PyPI through the `pypi` environment. The live model checks are opt-in before tagging. If distributing the portable command, attach the verified archive and checksum separately.

After publication, install the exact version from PyPI in a fresh environment, confirm the CLI and import agree, and check that the release notes, project links and rendered description work. If a release is faulty, document the affected versions and publish a corrected version. Preserve previous version identifiers.
