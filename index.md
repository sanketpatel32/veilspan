# Veilspan for Python

[Veilspan](https://sanketpatel32.github.io/veilspan/) replaces detected personal information with reversible placeholders on your computer. The stable Python package is version 0.1.0. Detection is powered by [Desert Ant Labs](https://desertant.com).

## Live browser playground

[Try your own text](https://sanketpatel32.github.io/veilspan/). The playground runs the v0.2.0 preview’s Structured Python rules in a browser worker, without the CLI or a model. It downloads the runtime, keeps the message and mapping in this tab and does not upload them. Use fictional data only. It can miss names and other details in prose.

Edit an example, review the masked text, choose **Restore a reply** and edit the sample draft. Choose **Restore details** to fill in known placeholders locally. Clear removes the current message, reply and mapping from the playground. It leaves your clipboard alone.

## When to use it

- **[Support replies](https://sanketpatel32.github.io/veilspan/#support).** Mask the customer’s phone and email before asking an AI assistant to draft a response. Restore the placeholders in the draft locally.
- **[Meeting notes](https://sanketpatel32.github.io/veilspan/#notes).** Turn a deadline and contact address into placeholders, then restore them in an action item.
- **[Bug reports](https://sanketpatel32.github.io/veilspan/#bug).** Replace emails and IP addresses before sharing a diagnostic log. Leave the shared copy masked.
- **[Intake forms](https://sanketpatel32.github.io/veilspan/#intake).** Check a synthetic patient ID, age and birth date using the healthcare profile.

Use this when you want to retain the relationship between a person and the surrounding text. A placeholder can still reveal context. Review the output before disclosing it.

## Installation for v0.1.0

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

Balanced, High Recall and Structured are three settings of Veilspan. Presidio and scrubadub are separate libraries in the [leaderboard](https://sanketpatel32.github.io/veilspan/benchmarks/). The stable package above uses the Desert Ant detector alone.

| Preview mode | When to use it | Trade-off |
| --- | --- | --- |
| Balanced | Start here for support tickets, email and mixed free text. The model and local rules work together. | Sensitive values can remain visible. |
| High Recall | Add English Presidio detection when missing a value is costly and a person can review the result. | More false alarms, memory and processing time. |
| Structured | Use rules alone on predictable fields like emails, IP addresses and labeled IDs in logs. | Names and organizations can pass through. |

The [mode guide](https://sanketpatel32.github.io/veilspan/benchmarks/#modes) shows measured speeds and how all three modes handle the same example. In the preview, the default `Redact()` can download the official CLI if absent on a supported host. The CLI caches its own Redact model. High Recall needs an optional Python extra and can fetch the English model on first use. Structured needs no model or network. None of these preview setup changes applies to PyPI v0.1.0.

## Running without a CLI in the v0.2.0 preview

The [Python backend](https://sanketpatel32.github.io/veilspan/guide/#python-only) runs the Structured rules for individual messages and batches. After installation it needs only Python 3.10 or later.

```python
from veilspan import Redact

messages = ["Email ana@example.org.", "Age: 34."]
with Redact(backend="python") as client:
    results = client.redact_many(messages)
    assert [r.redacted_text for r in results] == ["Email [EMAIL_1].", "Age: [AGE_1]."]
    assert [r.restore(r.redacted_text) for r in results] == messages
```

For a single message, `redact_structured(text)` uses the same rules. They may miss names or places in prose. The Python client can add English detection using the high-recall extra and `RedactionOptions(high_recall=True)`. This requires Presidio, spaCy and an English model. It skips Desert Ant, so the published High Recall measurements do not describe this combination.

## Ages in the v0.2.0 preview

The preview checks survey answers, ages in prose and age columns in simple tables. Balanced and High Recall can use names detected by the model to recognize a following age. The preview leaves group statistics outside the personal-age rules by default.

```python
from veilspan import RedactionOptions, redact_structured

text = "Age: 34. Mean age: 34. Payment: 34%."
options = RedactionOptions(include_age_statistics=True)
result = redact_structured(text, options)
assert result.redacted_text == "Age: [AGE_1]. Mean age: [AGE_1]. Payment: 34%."
assert result.restore(result.redacted_text) == text
```

This requires the unreleased preview. In the [age check](https://sanketpatel32.github.io/veilspan/benchmarks/#ages), Balanced hid 468 of 491 age annotations, up from 440 on the same 5,000 Nemotron documents. We used the misses to improve the rules. A separate replay of 18 affected documents masked six labeled group averages when enabled. [See the review and its limits](https://github.com/sanketpatel32/veilspan/blob/main/benchmarks/age-review.md).

## Redaction speed

We timed how long it took each Python tool to return masked text on 120 short messages, 20 from each of six datasets. The Structured preview processed 7,533.5 messages/s, scrubadub 3,068.1, Microsoft Presidio with Anonymizer 114.4, Balanced 70.5, Veilspan v0.1.0 60.8 and High Recall 52.2. High Recall matched 310 of 431 labels exactly. Structured matched 219.

These are median rates from three warm passes on one Windows PC. The sample averaged 275 characters per message. Downloads, startup, browser work and reply restoration are excluded. [Compare speed, latency and recall](https://sanketpatel32.github.io/veilspan/benchmarks/?sample=short), filter to [released tools](https://sanketpatel32.github.io/veilspan/benchmarks/?sample=short&released=1) or download the [CSV](https://sanketpatel32.github.io/veilspan/benchmarks/short-text.csv) and [JSON](https://sanketpatel32.github.io/veilspan/benchmarks/short-text.json).

## Reading the benchmark

The [preview retest](https://sanketpatel32.github.io/veilspan/benchmarks/?sample=retest#benchmarks) compares 81,100 labeled values on 15,752 English documents from Gretel, Nemotron, Gretel Finance, Ylemis India, Mozilla and Tamarillo. The three preview modes were rerun on the same records used in development. Scores for the three released configurations come from the original study. Balanced led on exact F1 at 59.74%. High Recall exposed the smallest fraction of sensitive characters, 14.92%, while masking 7.51% of other characters. This retest predates the age review. Download the [retest CSV](https://sanketpatel32.github.io/veilspan/benchmarks/results-retest-v0.2.0.csv) or [retest JSON](https://sanketpatel32.github.io/veilspan/benchmarks/results-retest-v0.2.0.json).

Exact F1 requires both ends of a labeled value to match. Check document miss rate and extra masking as well. The [original three-run study](https://sanketpatel32.github.io/veilspan/benchmarks/?sample=expanded&sort=docs_s#benchmarks) compares speed and memory on the same workloads. The [released versions](https://sanketpatel32.github.io/veilspan/benchmarks/?sample=expanded&released=1#benchmarks) filter excludes preview modes. The [original CSV](https://sanketpatel32.github.io/veilspan/benchmarks/results-expanded-v0.2.0.csv) and [original JSON](https://sanketpatel32.github.io/veilspan/benchmarks/results-expanded-v0.2.0.json) remain available.

## Limits and licensing

This is reversible masking. Detectors can miss sensitive values or hide useful text. See the [benchmark report](https://sanketpatel32.github.io/veilspan/benchmarks/README.md) for results by dataset and version. The 0.2.0 modes, industry profiles and batch API are preview measurements only.

The [Python wrapper](https://github.com/sanketpatel32/veilspan) is independent and licensed under Apache 2.0. The CLI fetches its model on first use and performs license checks. Production use of the Desert Ant software requires your own API key or an applicable offline license. This wrapper uses single-user CLI mode. Review the publisher’s [license](https://license.desertant.com/), [terms](https://license.desertant.com/terms) and [credit requirements](https://license.desertant.com/attribution).
