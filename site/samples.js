// Saved outputs of the Structured preview. Only fictional samples reach the code snippets.
const playgroundSamples = {
  support: {
    hint: "Put the email and phone number back into a draft.",
    title: "Support ticket",
    goal: "Ask an assistant to draft a return email without sharing the customer’s contact details.",
    masked: "My order arrived damaged. Email [EMAIL_1] or call [PHONE_1].",
    draft: "We’ll email a return label to [EMAIL_1] and call [PHONE_1] if needed.",
    values: { EMAIL_1: "maya@example.org", PHONE_1: "+1 202-555-0136" },
    evidence: "gretel",
  },
  bug: {
    hint: "Put the account details back into a private troubleshooting note.",
    title: "Bug report",
    goal: "File a bug report with the HTTP error intact and the account details masked.",
    masked: "Upload failed for [EMAIL_1] from [IP_ADDRESS_1]. HTTP 403.",
    draft: "Check upload access for [EMAIL_1] from [IP_ADDRESS_1].",
    values: { EMAIL_1: "lee@example.net", IP_ADDRESS_1: "192.0.2.18" },
    evidence: "tamarillo",
  },
  intake: {
    hint: "Restore the patient ID and birth date in a private copy.",
    title: "Intake form",
    goal: "Prepare a fictional case for review. The healthcare profile also recognizes labeled patient IDs.",
    masked: "Patient ID: [PATIENT_ID_1]. Age: [AGE_1]. DOB: [DATE_1].",
    draft: "Please confirm the date of birth [DATE_1] for patient [PATIENT_ID_1].",
    values: { PATIENT_ID_1: "PT-72901", AGE_1: "34", DATE_1: "29/02/92" },
    profile: "healthcare",
    evidence: "nemotron",
  },
  notes: {
    hint: "Put the recipient and deadline back into an action item.",
    title: "Meeting notes",
    goal: "Turn notes into action items without sending an email address or a deadline.",
    masked: "Send the revised proposal to [EMAIL_1] by [DATE_1].",
    draft: "Please send the proposal to [EMAIL_1] before [DATE_1].",
    values: { EMAIL_1: "maya@example.org", DATE_1: "March 12, 2027" },
    evidence: "mozilla",
  },
}

const sampleTokens = /\[([A-Z_]+_\d+)\]/g
function originalSample(sample) {
  return sample.masked.replace(sampleTokens, (_, key) => sample.values[key])
}

function sampleCode(sample) {
  return [
    "# Veilspan v0.2.0 preview · Structured",
    "from veilspan import RedactionOptions, redact_structured",
    "",
    "message = " + JSON.stringify(originalSample(sample)),
    'options = RedactionOptions(profile="' + (sample.profile || "general") + '")',
    "result = redact_structured(message, options)",
    "print(result.redacted_text)",
    "",
    "# Restore a trusted draft locally.",
    "draft = " + JSON.stringify(sample.draft),
    "print(result.restore(draft))",
  ].join("\n")
}
