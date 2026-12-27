"""Use fictional data to inspect a redacted log and count detections."""

from veilspan import redact_structured

event = "POST /checkout failed from 192.0.2.42"
event += "\nAuthorization: Bearer demo-token-only"
result = redact_structured(event)
print(result.redacted_text)
print(result.summary()["by_label"])
