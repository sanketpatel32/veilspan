from veilspan import redact_structured

text = "Please email maya@example.org about the refund."
result = redact_structured(text)
print(result.redacted_text)

draft = "I sent the receipt to [EMAIL_1]."
print(result.restore(draft))
