# Run the examples

Use Python 3.10+ in the repository root or the extracted source distribution. All four examples run with the base package. They use fictional data and need no model, CLI or network connection after installation.

```sh
python -m pip install "veilspan==0.2.0"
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

For [JSON events, selective masking and model-backed modes](https://sanketpatel32.github.io/veilspan/guide/#recipes), see the Python guide.
