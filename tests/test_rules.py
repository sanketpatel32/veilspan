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
