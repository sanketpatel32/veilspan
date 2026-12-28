"""Invented inputs. The fast structured path must not launch a model."""

import pytest

from veilspan import Label, RedactionOptions, redact_structured


@pytest.mark.parametrize(
    ("value", "label"),
    [
        ("2024-02-29", Label.DATE),
        ("2026/2/9", Label.DATE),
        ("31/12/2026", Label.DATE),
        ("12/31/2026", Label.DATE),
        ("3rd September 2000", Label.DATE),
        ("Apr 22, 1991", Label.DATE),
        ("09:54:36", Label.TIME),
        ("3:15 PM", Label.TIME),
        ("MRN-23456", Label.MEDICAL_RECORD_NUMBER),
        ("MED50001635", Label.MEDICAL_RECORD_NUMBER),
        ("EMP123456", Label.EMPLOYEE_ID),
        ("CID-123456", Label.CUSTOMER_ID),
        ("CUST123453", Label.CUSTOMER_ID),
        ("sample+demo@example.org", Label.EMAIL),
        ("192.0.2.45", Label.IP_ADDRESS),
        ("000-00-0001", Label.SSN),
        ("+1 (202) 555-0123 ext. 81", Label.PHONE),
        ("+442079460123", Label.PHONE),
        ("4111 1111 1111 1111", Label.CREDIT_CARD),
        ("GB29 NWBK 6016 1331 9268 19", Label.BANK_ACCOUNT),
        ("GB29NWBK60161331926819", Label.BANK_ACCOUNT),
        ("12 Oak Street", Label.STREET_ADDRESS),
    ],
)
def test_structured_offsets(value, label):
    text = f"🚲   {value}.\n"
    result = redact_structured(text)
    assert len(result) == 1
    item = result.items[0]
    assert item.label == label
    assert item.source == "rule"
    assert text[item.start : item.end] == item.original == value
    assert result.redacted_text == f"🚲   [{label}_1].\n"
    assert result.restore(result.redacted_text) == text


@pytest.mark.parametrize(
    "text",
    [
        "2023-02-29 on 12/45/2022",
        "25:79 on June 31, 2011",
        "invoice dated this year",
        "MRN is pending. Employee ID: unknown.",
        "1.5.3, v2024-03-11, port 999.300.0.1",
        "4111111111111112",
        "GB30 NWBK 6016 1331 9268 19",
        "009988",
        "CID-1234 CUST-12345678901234 2024-13-01",
        "Version 3.14.1.0 is installed",
    ],
)
def test_negative_controls(text):
    assert not redact_structured(text)


@pytest.mark.parametrize(
    ("profile", "text", "value", "label"),
    [
        ("general", "Employee no. 80000", "80000", Label.EMPLOYEE_ID),
        ("general", "customer ID: AB-40508", "AB-40508", Label.CUSTOMER_ID),
        (
            "general",
            "Medical record number is 120-4839",
            "120-4839",
            Label.MEDICAL_RECORD_NUMBER,
        ),
        ("healthcare", '{"patient_id": "QZ-12901"}', "QZ-12901", Label.PATIENT_ID),
        ("healthcare", "Insurance number: PL90024", "PL90024", Label.HEALTH_PLAN_ID),
        ("healthcare", "NPI: 0123456789", "0123456789", Label.PROVIDER_ID),
        ("finance", "bank account no. 12345678", "12345678", Label.BANK_ACCOUNT),
        ("finance", "Routing number 011000015", "011000015", Label.ROUTING_NUMBER),
        ("finance", "tax ID 12-4567890", "12-4567890", Label.TAX_ID),
        ("finance", "CVV: 321", "321", Label.PAYMENT_CODE),
        ("finance", "SWIFT: ABCDGB22", "ABCDGB22", Label.SWIFT_CODE),
        ("finance", "Payment ref: XX-004091", "XX-004091", Label.TRANSACTION_ID),
    ],
)
def test_profiles(profile, text, value, label):
    if profile != "general":
        assert not redact_structured(text)
    result = redact_structured(text, RedactionOptions(profile=profile))
    assert [(i.label, i.original) for i in result] == [(label, value)]
    assert result.restore(result.redacted_text) == text


def test_filtering_and_literal_collision():
    r = redact_structured(
        "[DATE_1] 2024-04-10 2024-04-10 qa@example.net",
        RedactionOptions(labels=frozenset({Label.DATE})),
    )
    assert r.redacted_text == "[DATE_1] [DATE_2] [DATE_2] qa@example.net"
    assert r.restore(r.redacted_text) == r.original_text
    assert r.summary() == {
        "detections": 2,
        "characters_masked": 20,
        "by_label": {"DATE": 2},
        "by_source": {"rule": 2},
    }


def test_no_implicit_fallbacks():
    with pytest.raises(ValueError, match="high_recall"):
        redact_structured("test", RedactionOptions(high_recall=True))
    with pytest.raises(ValueError, match="profile"):
        RedactionOptions(profile="bank")
    with pytest.raises(TypeError, match="high_recall"):
        RedactionOptions(high_recall="false")
    with pytest.raises(TypeError, match="string"):
        redact_structured(b"not a string")


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("**Employee ID:** ENG-0098", "ENG-0098"),
        ("**Medical record number**: X70200", "X70200"),
        ("*Customer ID:* CL9999", "CL9999"),
        ("| Employee ID | A7024 |", "A7024"),
    ],
)
def test_form_markup(text, value):
    assert redact_structured(text).items[0].original == value


def test_custom_terms_are_literal_private_and_reversible():
    terms = ["Élo.*", "Project A", "Élo.*"]
    options = RedactionOptions(custom_terms=terms)
    terms.clear()
    assert options.custom_terms == ("Élo.*", "Project A")
    assert "Project A" not in repr(options)
    text = "🔒 [CUSTOM_1] Élo.* Élodie Project A project a Élo.* test@example.org"
    result = redact_structured(text, options)
    assert result.redacted_text == (
        "🔒 [CUSTOM_1] [CUSTOM_2] Élodie [CUSTOM_3] project a [CUSTOM_2] [EMAIL_1]"
    )
    assert result.restore(result.redacted_text) == text
    assert result.summary()["by_label"] == {"CUSTOM": 3, "EMAIL": 1}
    assert "Project A" not in repr(result)
    assert all(text[i.start : i.end] == i.original for i in result)


def test_custom_terms_merge_overlaps_and_obey_filters():
    text = "ababa: foo@example.org ticket"
    terms = ("aba", "example.org ticket")
    result = redact_structured(text, RedactionOptions(custom_terms=terms))
    assert result.redacted_text == "[CUSTOM_1]: [EMAIL_1]"
    assert result.restore(result.redacted_text) == text
    only = RedactionOptions(labels={Label.CUSTOM}, custom_terms=terms)
    assert redact_structured(text, only).redacted_text == "[CUSTOM_1]: foo@[CUSTOM_2]"
    email = RedactionOptions(labels={Label.EMAIL}, custom_terms=terms)
    assert redact_structured(text, email).redacted_text == "ababa: [EMAIL_1] ticket"


@pytest.mark.parametrize("terms", ["abc", b"abc", (3,), ("",), (" \t",)])
def test_custom_terms_reject_invalid_input(terms):
    with pytest.raises((TypeError, ValueError), match="custom"):
        RedactionOptions(custom_terms=terms)


@pytest.mark.parametrize(
    "value,label",
    [
        ("2001:0db8:85a3:0000:0000:8a2e:0370:7334", Label.IP_ADDRESS),
        ("0:0:0:0:0:ffff:192.0.2.10", Label.IP_ADDRESS),
        ("FE80::ABCD", Label.IP_ADDRESS),
        ("9:08 pm", Label.TIME),
        ("23:59:59.123Z", Label.TIME),
        ("000-12-3456", Label.SSN),
        ("p.o. box 123", Label.STREET_ADDRESS),
        ("४२ Maple Road", Label.STREET_ADDRESS),
    ],
)
def test_optimized_scans_keep_unicode_boundaries(value, label):
    only = RedactionOptions(labels={label})
    text = f"İ🚲\n{value}."
    result = redact_structured(text, only)
    assert [(i.original, i.span) for i in result] == [(value, (3, 3 + len(value)))]
    assert result.restore(result.redacted_text) == text
    # A dotted IPv4 tail is still a valid independent match after the colon.
    adjacent = redact_structured("é" + value, only)
    assert [i.original for i in adjacent] == (
        ["192.0.2.10"] if "ffff:" in value else []
    )


@pytest.mark.parametrize("size", range(13, 20))
def test_card_checksum_across_lengths_and_separators(size):
    only = RedactionOptions(labels={Label.CREDIT_CARD})
    body = "123456789012345678"[: size - 1]
    total = 0
    for i, digit in enumerate(reversed(body)):
        value = int(digit) * (2 if i % 2 == 0 else 1)
        total += value // 10 + value % 10
    for check in range(10):
        digits = body + str(check)
        for sep in ("", "-", " "):
            number = sep.join(digits[i : i + 4] for i in range(0, size, 4))
            assert bool(redact_structured(number, only)) == ((total + check) % 10 == 0)
    assert not redact_structured("0" * size, only)


def test_iban_stops_before_an_unrelated_uppercase_word():
    value = "GB29 NWBK 6016 1331 9268 19"
    text = f"Account {value} UPDATE"
    result = redact_structured(text)
    assert result.redacted_text == "Account [BANK_ACCOUNT_1] UPDATE"
    assert result.restore(result.redacted_text) == text
