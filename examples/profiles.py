"""Mask labeled fields in two fictional records with Python alone."""

from veilspan import RedactionOptions, redact_structured

healthcare = RedactionOptions(profile="healthcare")
record = "Patient ID: QZ-12901. Age: 34. DOB: 29/02/92."
print(redact_structured(record, healthcare).redacted_text)

finance = RedactionOptions(profile="finance")
payment = "Payment ref: PAY-72831. Amount: $48."
print(redact_structured(payment, finance).redacted_text)
