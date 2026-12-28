# Run the examples

For HTTP handlers, see [FastAPI, Django, Flask and Starlette](web/README.md). Those examples use separate framework dependencies.

Use Python 3.10+ with Veilspan 0.3.0. Run the examples from the repository root or the extracted source distribution. The four examples below use fictional data and need no model, CLI or network connection after installation.

```sh
python -m pip install "veilspan==0.3.0"
python examples/quickstart.py
python examples/logs.py
python examples/profiles.py
python examples/batch_csv.py examples/tickets.csv
```

| File | What to check |
| --- | --- |
| [quickstart.py](quickstart.py) | The draft keeps the email placeholder until you call `restore` locally. |
| [logs.py](logs.py) | Both the IP address and the fake bearer token are replaced. The counts contain no token values. |
| [profiles.py](profiles.py) | The healthcare profile masks a patient ID, age and birthday. The finance profile masks the payment reference and leaves the amount visible. |
| [batch_csv.py](batch_csv.py) | Only the masked `message` column is written. Ticket IDs and owner names are deliberately dropped. |

The [sample CSV](tickets.csv) contains one duplicate. Results preserve row order. To adapt the script, pass a UTF-8 file with a single column named `message` and any number of other columns. The script processes up to 100 rows per batch. It reads quoted fields with the Python CSV parser and discards each batch’s restore mappings. A malformed row can stop an export after earlier rows have been written.

Review output in a text editor before sharing. Unmatched text can remain visible. Treat untrusted CSV cells as text when importing into spreadsheets. These examples do not escape spreadsheet formulas or remove sensitive information from arbitrary metadata.

## Faster Balanced batches

To use a local model in the [CSV example](batch_csv.py), run these commands after installing the package.

```sh
python -m veilspan setup
python examples/batch_csv.py --balanced examples/tickets.csv
```

The script opens one Balanced client for the entire file. Identical messages within a 100-row chunk share a model call. For your own code, open the client outside the loop and keep each result with its source message for restoration.

```python
from veilspan import Redact

batches = [
    ["Email maya@example.org", "Call +1 202-555-0136"],
    ["Email ana@example.org", "Email ana@example.org"],
]
with Redact() as client:
    for batch in batches:
        for result in client.redact_many(batch):
            print(result.redacted_text)
```

### Standalone fields

The CSV script also includes `redact_fields(client, fields)`. A single rule covering an entire field wins any overlap with a model detection. For example, the script can mask `maya@example.org` without a model call. It sends the full text of `Email Maya at maya@example.org` to Balanced so the model can still catch the name. Partial or combined matches also use Balanced. High Recall always uses the regular client.

This shortcut is in the repository example. It adds a rules check to each input, so use the usual `client.redact_many` for batches of prose. Keep each message intact because removing context can change its detections.

To process a list of standalone fields from the repository root, use the same helper as the CSV script.

```python
from examples.batch_csv import redact_fields
from veilspan import Redact

with Redact() as client:
    records = redact_fields(client, ["maya@example.org", "Maya Chen", "192.0.2.15"])
    for record in records:
        print(record.redacted_text)
```

### Multiple clients

The [parallel batch experiment](parallel_batch.py) runs a model per worker. One warm client handled more messages per second than two or four on our test PC. Check throughput and memory on your workload before scaling up.

See the [batch measurements](https://github.com/sanketpatel32/veilspan/tree/v0.3.0/benchmarks#balanced-batches), [runtime requirements](https://sanketpatel32.github.io/veilspan/guide/#runtime) and [other Python examples](https://sanketpatel32.github.io/veilspan/guide/#recipes).
