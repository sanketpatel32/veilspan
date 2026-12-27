"""Synthetic international contact and field boundaries."""

import pytest

from veilspan import Label, RedactionOptions, redact_structured


@pytest.mark.parametrize(
    ("field", "value", "label"),
    [
        ("Call ", "+91 90000 00000", Label.PHONE),
        ("Name: ", "Nora O’Neil", Label.PERSON),
        ("Name: Dr. ", "Lee Sample", Label.PERSON),
        ("First name: ", "lee", Label.GIVEN_NAME),
        ("**Full Name:** ", "Élodie van Dijk", Label.PERSON),
        ("First name: ", "Zoë", Label.GIVEN_NAME),
        ("Last name: ", "O'Neill", Label.SURNAME),
        ("Username: ", "example.user_2", Label.USERNAME),
        ("Tel: ", "+44 20 7946 0958 ext. 31", Label.PHONE),
        ("Call ", "+33 1 23 45 67 89", Label.PHONE),
        ("Tel: ", "+61 (0)2 5550 0100", Label.PHONE),
        ("Mobile number: ", "9000000000", Label.PHONE),
        ("Phone: ", "12025550101 extension 7", Label.PHONE),
        ("Client ", "2001:db8::7", Label.IP_ADDRESS),
        ("From ", "::ffff:192.0.2.10", Label.IP_ADDRESS),
        ("Local ", "::1", Label.IP_ADDRESS),
        ("Local ", "dead:beef::abcd", Label.IP_ADDRESS),
        ("PAN: ", "ABCDE1234F", Label.TAX_ID),
        ("PAN card no. ", "ABCDE1234F", Label.TAX_ID),
        ("GSTIN: ", "12ABCDE1234F1Z9", Label.TAX_ID),
        ("Aadhaar: ", "0000 1111 2222", Label.GOVERNMENT_ID),
        ("Voter ID: ", "ABC0001234", Label.GOVERNMENT_ID),
        ("Passport: ", "X0001234", Label.PASSPORT),
        ("Vehicle registration: ", "XX 01 ZZ 0001", Label.IDENTIFIER),
        ("IFSC: ", "TEST0001234", Label.ROUTING_NUMBER),
        ("UPI ID: ", "example@bank", Label.BANK_ACCOUNT),
        ("Account ID: ", "TEST_00000_001", Label.CUSTOMER_ID),
        ("Clinic ", "MRN-000001-09", Label.MEDICAL_RECORD_NUMBER),
        ("Medical ID is ", "RX-001-00042", Label.MEDICAL_RECORD_NUMBER),
        ("At ", "101 Cedar Nagar, Sample City 411001", Label.STREET_ADDRESS),
        ("Visit ", "42 Sector 14, Sample City 411001", Label.STREET_ADDRESS),
    ],
)
def test_complete_value(field, value, label):
    text = f"🌱 {field}{value}."
    result = redact_structured(text)
    assert [(i.label, i.original) for i in result] == [(label, value)]
    assert result.redacted_text == f"🌱 {field}[{label}_1]."
    assert result.restore(result.redacted_text) == text


@pytest.mark.parametrize(
    "text",
    [
        "Count 1234567890",
        "Company name: Meadow Farms",
        "File name: Project Report",
        "Name: Not available",
        "Field name: Customer ID",
        "Order 123 Widgets, Invoice 123456",
        "123 items, batch 100001",
        "Move 123 Units, Order 100001",
        "Phone: 1234",
        "Version 4.20.1.0",
        "PAN: ABCD1234",
        "IFSC code: ABCD1234567",
        "Vehicle: AB123",
        "UPI ID: unknown",
        "Aadhaar: 0000 1111",
        "SSH flags :: verbose",
        "Not an IP: 2001::db8::1",
        "Payment is +12 34 56",
        "Build ABCDE1234F",
        "Version v1.2.3",
    ],
)
def test_contact_controls(text):
    assert not redact_structured(text)


def test_bracketed_host_keeps_port_and_url():
    text = "https://[2001:db8::1234]:8080/path"
    result = redact_structured(text)
    assert result.redacted_text == "https://[[IP_ADDRESS_1]]:8080/path"
    assert result.restore(result.redacted_text) == text


def test_address_age_and_phone_separate():
    text = "Address: 9 North Road age 29, phone: +91 90000 00000"
    result = redact_structured(text)
    assert (
        result.redacted_text
        == "Address: [STREET_ADDRESS_1] age [AGE_1], phone: [PHONE_1]"
    )
    ages = redact_structured(text, RedactionOptions(labels={Label.AGE}))
    assert [i.original for i in ages] == ["29"]


def test_email_does_not_become_payment_id():
    text = "UPI contact: qa@example.net"
    assert not redact_structured(text, RedactionOptions(labels={Label.BANK_ACCOUNT}))
    assert redact_structured(text).redacted_text == "UPI contact: [EMAIL_1]"


def test_name_stops_before_age_in_same_line():
    r = redact_structured("Name: Taylor J. Sample Age: 29, Name: unknown")
    assert r.redacted_text == "Name: [PERSON_1] Age: [AGE_1], Name: unknown"
    assert redact_structured("My name is Lee Sample and I am 24.").redacted_text == (
        "My name is [PERSON_1] and I am [AGE_1]."
    )


def test_distinct_first_and_last_fields():
    text = '{"first_name":"Ana","last_name":"Sample","age":27}'
    r = redact_structured(text)
    assert (
        r.redacted_text
        == '{"first_name":"[GIVEN_NAME_1]","last_name":"[SURNAME_1]","age":[AGE_1]}'
    )
    assert r.restore(r.redacted_text) == text


@pytest.mark.parametrize(
    ("value", "label"),
    [
        ("4111111111111111", Label.CREDIT_CARD),
        ("GB29NWBK60161331926819", Label.BANK_ACCOUNT),
        ("+442079460123", Label.PHONE),
        ("202.555.0101", Label.PHONE),
        ("(202) 555-0101", Label.PHONE),
    ],
)
def test_token_boundaries_after_prefilter(value, label):
    only = RedactionOptions(labels={label})
    for prefix in ("", "🚲", "(", "\n", "İ "):
        r = redact_structured(prefix + value, only)
        assert [i.original for i in r] == [value]
    for prefix in ("x", "_", "Ä", "9"):
        assert not redact_structured(prefix + value, only)
