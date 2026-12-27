# Releasing Veilspan

Publishing a GitHub release triggers the [PyPI workflow](.github/workflows/publish.yml). Building packages locally does not publish them.

## Before tagging

1. Run the [contributor checks](CONTRIBUTING.md) and confirm the operating system and Python matrix is green. Exercise the optional models separately with cached dependencies. Record any skipped integrations.
2. Update `src/veilspan/_version.py`, the changelog, examples, reference and candidate links. Confirm which wheel the browser demo and each published benchmark actually use. Preserve historical results.
3. For detector changes, compare accuracy, extra masking, CPU, memory, throughput and download size against the previous build. Include a separate evaluation set and note where development data was reused.
4. Build from a clean checkout using `uv build` and `uv run python tools/build_portable.py`. Run `uvx twine check --strict dist/*.whl dist/*.tar.gz` in a POSIX shell with only the candidate distributions present. Inspect archive contents for the type marker, license, notices and absence of caches, credentials or model weights.
5. In fresh environments, install the wheel and source archive separately. Run `veilspan --version`, `veilspan setup --backend python`, the examples and a JSON Lines smoke test. Run the portable archive with `python -I -S`. Check downloads and setup behavior with and without native helpers.

## Publishing

Use a tag matching `v` followed by the exact package version. Mark candidates as prereleases. Review the change notes and deployment limitations before publishing the GitHub release. The workflow builds from that tag, validates metadata and version, tests the wheel and uses the protected `pypi` environment. Only the wheel and source archive go to PyPI. If distributing the portable command, attach the verified archive and checksum separately.

After publication, install the exact version from PyPI in a fresh environment, confirm the CLI and import agree, and check that the release notes, project links and rendered description work. If a release is faulty, document the affected versions and publish a corrected version. Preserve previous version identifiers.
