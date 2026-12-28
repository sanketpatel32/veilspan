# Reporting security issues

If Veilspan exposes input through a traceback, bypasses a selected detector, restores the wrong record, or loads an unexpected executable, please report it privately.

Use [GitHub’s private vulnerability report form](https://github.com/sanketpatel32/veilspan/security/advisories/new) when available. If you cannot open it, ask the [maintainer](https://github.com/sanketpatel32) for a private contact channel in a new issue. Say only that you need a security contact. Keep details out of public issues and pull requests.

Include the affected version, operating system, Python version, backend, configuration, expected behavior and a minimal reproduction using invented values. Explain who could see the output and what changed. Never send working credentials, real customer records, private keys, restoration maps or unfiltered logs.

Report ordinary missed formats and false positives with a [synthetic detection example](https://github.com/sanketpatel32/veilspan/issues/new/choose). If you are unsure whether a bug could disclose data, use the private route first.

## Version and scope

Start with the latest stable version and mention if the problem also affects a release candidate. Older versions have no guaranteed backports. Indicate whether the issue occurs in local rules, the optional English analyzer, or the Desert Ant integration.

## Handling sensitive data

- Treat original text, custom terms, result objects, exports from `to_dict()` and restored replies as sensitive. Share only reviewed masked output.
- Keep the mapping scoped to one document and one recipient. Validate drafts before restoration. Known placeholders can be inserted into a reply by someone else.
- Apply input limits, handle errors and check process exit codes. A failed stream may already have written earlier records. Avoid fallback paths that forward the original.
- Use `Redact(backend="python")` without extras for offline processing after installation. `VEILSPAN_AUTO_DOWNLOAD=0` disables Veilspan’s downloads. The external model runtime manages its own connections.
