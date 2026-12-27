# Veilspan releases

## 0.2.0

[PyPI](https://pypi.org/project/veilspan/0.2.0/) · [Installation guide](https://sanketpatel32.github.io/veilspan/guide/) · [Examples](https://github.com/sanketpatel32/veilspan/tree/v0.2.0/examples) · [Changes from 0.1.0](https://github.com/sanketpatel32/veilspan/compare/v0.1.0...v0.2.0)

- Mask one string with `redact_structured(text)` or batch records with `Redact(backend="python")`. Both run offline after installation without a CLI or model.
- Use local rules alongside the default Desert Ant model. The optional `high-recall` extra adds English analysis with Presidio and spaCy.
- Recognize more ages, birthdays, international phone numbers, network addresses, labeled identifiers and credentials. Healthcare and finance profiles add matching for domain-specific fields.
- Count detections with `result.summary()`, inspect sources and offsets, and restore replies without expanding placeholders inside original values.
- Prepare model dependencies using `python -m veilspan setup`. On supported platforms Veilspan can download and verify the CLI automatically.

### Migrating from 0.1.0

Run `python -m pip install --upgrade veilspan`. Existing `Redact()` and `Redact.from_pretrained()` calls still use Desert Ant. They now include additional rules, so review new labels, token numbering and output snapshots before rollout. Always restore a draft with its original result. Never reconstruct its mapping by processing the text again.

If your environment prohibits downloads, use the Python backend without extras. For the model, provide the CLI via `VEILSPAN_CLI` and set `VEILSPAN_AUTO_DOWNLOAD=0` to disable Veilspan’s own downloads. The CLI manages its own model and license checks. Review [runtime and deployment requirements](https://sanketpatel32.github.io/veilspan/guide/#runtime).

The [benchmark report](https://sanketpatel32.github.io/veilspan/benchmarks/) identifies the builds used in each study. Those measurements predate publication and include development data.

## 0.1.0

[PyPI](https://pypi.org/project/veilspan/0.1.0/) · [Original guide](https://github.com/sanketpatel32/veilspan/blob/v0.1.0/README.md)

The first release provided a Python client for the separately installed Desert Ant CLI, label filters and local placeholder restoration.
