# Veilspan for Python

[Veilspan](https://sanketpatel32.github.io/veilspan/) replaces detected personal information with reversible placeholders on your computer. The stable Python package is version 0.1.0. Detection is powered by [Desert Ant Labs](https://desertant.com).

## When to use it

- **Support replies.** Remove the customer’s name and email before asking an AI assistant to draft a response. Restore the placeholders in the draft locally.
- **Meeting notes.** Mask attendees’ contact details, summarize the reviewed notes, and restore the names in a private copy.
- **Bug reports.** Replace emails and IP addresses before sharing a diagnostic log. Leave the shared copy masked.

Use this when you want to retain the relationship between a person and the surrounding text. A placeholder can still reveal context. Review the output before disclosing it.

## Installation

Install [the official Desert Ant CLI](https://github.com/Desert-Ant-Labs/desert-ant-cli#install) and check that `desertant --version` works. Veilspan was tested with CLI 1.4.0. If the executable is outside your PATH, set `VEILSPAN_CLI` to its absolute path.

Install the wrapper using Python 3.10 or newer.

```sh
python -m pip install veilspan
```

## Draft a support reply

This example uses invented data and a fixed draft. No AI service is called.

```python
from veilspan import Redact

ticket = (
    "Hi, I'm Maya Chen. My order arrived damaged. "
    "Please email a return label to maya@example.org."
)

with Redact() as client:
    result = client.redaction(ticket)
    print(result.redacted_text)

    # Review the masked text before sharing it with an AI assistant.
    draft = "Hi [GIVEN_NAME_1], I'll send a return label to [EMAIL_1]."
    private_reply = result.restore(draft)
    assert private_reply == "Hi Maya, I'll send a return label to maya@example.org."
```

The tested CLI returned the following text.

```text
Hi, I'm [GIVEN_NAME_1] [SURNAME_1]. My order arrived damaged. Please email a return label to [EMAIL_1].
```

Only share the text you have checked. The original text, `result.items`, `result.to_dict()` and the restored reply can all contain private information. Restore only known placeholders from the same record, review generated drafts, and never show restored values to an untrusted recipient.

## API for version 0.1.0

- Use a `with Redact() as client:` block to manage one local CLI process. Reuse it for multiple documents.
- `client.redaction(text)` returns a `RedactionResult`. Read `redacted_text` for the masked text. Use `restore(reply)` to substitute the original values in a reply.
- Items have a label, placeholder, original value, confidence and half-open Python character offsets. `text[item.start:item.end]` is the original value.
- `RedactionOptions` accepts `minimum_confidence`, `labels` and `consistent_placeholders`. Filtering leaves unselected categories visible. The default neural confidence threshold is 0.6.
- [Stable API documentation](https://raw.githubusercontent.com/sanketpatel32/veilspan/v0.1.0/README.md) includes filtering and licensing examples.

## Choosing a mode in the v0.2.0 preview

Balanced, High Recall and Structured are three settings of Veilspan. Presidio and scrubadub are separate libraries in the [leaderboard](https://sanketpatel32.github.io/veilspan/#benchmarks). The stable package above uses the Desert Ant detector alone.

| Preview mode | When to use it | Trade-off |
| --- | --- | --- |
| Balanced | Start here for support tickets, email and mixed free text. The model and local rules work together. | Sensitive values can remain visible. |
| High Recall | Add English Presidio detection when missing a value is costly and a person can review the result. | More false alarms, memory and processing time. |
| Structured | Use rules alone on predictable fields like emails, IP addresses and labeled IDs in logs. | Names and organizations can pass through. |

The [mode guide](https://sanketpatel32.github.io/veilspan/#modes) shows measured speeds and how all three modes handle the same example. In the preview, a model-backed call can download the official CLI if absent on a supported host. The CLI caches its own Redact model. High Recall needs an optional Python extra and can fetch the English model on first use. Structured needs no model or network. None of these preview setup changes applies to PyPI v0.1.0.

## Reading the benchmark

The expanded evaluation scores 15,752 distinct English documents and 81,100 labeled values from Gretel, Nemotron, Gretel Finance, Ylemis India, Mozilla and Tamarillo. For each configuration, we measured three passes after warm-up. The [released versions](https://sanketpatel32.github.io/veilspan/?sample=expanded&released=1#benchmarks) filter excludes the three preview modes.

Exact F1 requires both ends of a labeled value to match. Check document miss rate and extra masking as well. A short chat message and a long financial document can take very different amounts of time to process. Compare speed on the same workload. The [CSV](https://sanketpatel32.github.io/veilspan/benchmarks/results-expanded-v0.2.0.csv) includes per-dataset and combined measurements. The [JSON](https://sanketpatel32.github.io/veilspan/benchmarks/results-expanded-v0.2.0.json) also includes per-field counts, per-pass rates and confidence intervals.

## Limits and licensing

This is reversible masking. Detectors can miss sensitive values or hide useful text. See the [benchmark report](https://sanketpatel32.github.io/veilspan/benchmarks/README.md) for results by dataset and version. The 0.2.0 modes, industry profiles and batch API are preview measurements only.

The [Python wrapper](https://github.com/sanketpatel32/veilspan) is independent and licensed under Apache 2.0. The CLI fetches its model on first use and performs license checks. Production use of the Desert Ant software requires your own API key or an applicable offline license. This wrapper uses single-user CLI mode. Review the publisher’s [license](https://license.desertant.com/), [terms](https://license.desertant.com/terms) and [credit requirements](https://license.desertant.com/attribution).
