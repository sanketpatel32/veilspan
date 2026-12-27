# Getting help

Start with the [Python and CLI reference](index.md), [working examples](examples/README.md) or [upgrade notes](CHANGELOG.md).

## Check your installation

```sh
python -m pip show veilspan
python -m veilspan setup --backend python
```

The second command uses a fictional email and checks that masking and restoration agree. If `veilspan` is missing from your shell, activate the environment in which you installed the package. The console command and streaming filter require 0.3 or a checkout of the release candidate. The [published 0.2 guide](https://sanketpatel32.github.io/veilspan/guide/) covers earlier installs.

For missing models or restricted networks, see [runtime setup](index.md#model-setup-and-troubleshooting). For a slow workload, include the approximate record size, batch size, term count, backend and whether the timing includes initialization.

## Ask for help

[Open an issue](https://github.com/sanketpatel32/veilspan/issues/new/choose) with the version, operating system, Python version and the smallest fictional example that reproduces the problem. Describe expected and actual output. Avoid pasting full environment dumps, original reports, live credentials or restoration maps.

For a possible data disclosure, [report it privately](SECURITY.md).
