from veilspan import Redact

with Redact.from_pretrained() as client:
    result = client.redaction("Email Anna at anna@example.org.")
    print(result.redacted_text)
    assert result.restore(result.redacted_text) == result.original_text
