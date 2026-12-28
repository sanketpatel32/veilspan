"""Check new matches through both the installed accelerator and portable rules."""

import pytest

from veilspan import Label, RedactionOptions, _patterns, _rules, redact_structured


@pytest.mark.parametrize(
    "before,value,after,label",
    [
        ("Dear Dr. ", "Maya J. Chen", ",", Label.PERSON),
        ("I, ", "Ana van Dijk", ", agree.", Label.PERSON),
        ("Patient: ", "Jo O'Neil", " is 37.", Label.PERSON),
        ("Regards,\r\n", "Lee Carter", "\n", Label.PERSON),
        ("Signed by ", "Jean-Luc Moore", " today.", Label.PERSON),
        ("Member ", "Zoë García", " called.", Label.PERSON),
        ("Referred by Dr. ", "Ana Peña", ".", Label.PERSON),
        ("Payroll: ", "Sam Carter", ", paid.", Label.PERSON),
        ("Admission of ", "Jo van Dijk", " on Monday", Label.PERSON),
        ("KYC review for ", "Mina Rao", " is pending.", Label.PERSON),
        ("I'm ", "Jean-Luc Green", ".", Label.PERSON),
        ('{"customerName": "', "Anna Lee", '"}', Label.PERSON),
        ("patient_name = ", "Lee Smith", "", Label.PERSON),
        ("contact-name: ", "Maya Jones", "", Label.PERSON),
        ("Credit card: ", "4111 1111 1111 1112", ".", Label.CREDIT_CARD),
        ("Debit card number is ", "4111111111111112", "", Label.CREDIT_CARD),
        ('{"card_number": "', "4111-1111-1111-1112", '"}', Label.CREDIT_CARD),
        ("Due ", "29th day of February, 2024", ".", Label.DATE),
        ("Dated ", "1st of March 2001", ".", Label.DATE),
        ("SSN: ", "123 45 6789", ".", Label.SSN),
        ("Social security number = ", "123456789", "", Label.SSN),
        ("Visit ", "https://example.org", ".", Label.URL),
        ("Open (", "https://example.org/users/ana?q=a(b)", ").", Label.URL),
        ("", "https://example.org/download?id=123", "!", Label.URL),
        ("Invoice date ", "29.02.2024", ".", Label.DATE),
        ("Event ", "2024.12.31", "", Label.DATE),
        ("For ", "acct_12345_888", ",", Label.CUSTOMER_ID),
        ("Account number: ", "1234-5678-9012", ".", Label.BANK_ACCOUNT),
        ('{"account_number": "', "AB1234567", '"}', Label.BANK_ACCOUNT),
        ("Routing number: ", "011000015", "", Label.ROUTING_NUMBER),
        ("Bank routing number is ", "123456789", ".", Label.ROUTING_NUMBER),
    ],
)
def test_contextual_match(before, value, after, label, monkeypatch):
    text = before + value + after
    result = redact_structured(text)
    assert result.redacted_text == before + f"[{label.value}_1]" + after
    assert result.restore(result.redacted_text) == text
    assert [i.original for i in result] == [value]
    monkeypatch.setattr(_rules, "_prefilter", None)
    monkeypatch.setattr(_patterns, "_compile", None)
    assert redact_structured(text) == result
    assert not redact_structured(text, RedactionOptions(labels={Label.AGE}))


@pytest.mark.parametrize(
    "text",
    [
        "Dear Support Team, please help.",
        "Dear Hiring Manager,",
        "Please contact Customer Support",
        "Onboarding: Sales Team",
        "I am Project Manager",
        "KYC check for Account Holder",
        "companyName: Sample Systems",
        "Debit card: 41111111111111121111",
        "Card number: 4111 1111 1111 1112 1234",
        "Card number: 4111111111111112.90",
        "Ticket number: 4111111111111112",
        "Card status: retry order 4111 1111 1111 1112",
        "29th day of February, 2023",
        "Patient Portal Login",
        "Order for Project Maple",
        "Customer Service Department",
        "Account holder is not specified.",
        "I am reading a book.",
        "Count: 123456789",
        "SSN: 1234567890",
        "SSN: 123 45 678",
        "release 2024.10.02",
        "Build: 1.2.2025.4",
        "01.13.2024.7",
        "29.02.2023",
        "Read https://example.org/about-us.",
        "https://example.org/",
        "file_12345_6789.csv",
        "Account number: 1234",
        "Routing number: 1234567890",
        "Routing number: 123456789.67",
        "Count 123456789",
    ],
)
def test_false_alarm_controls(text):
    assert not redact_structured(text)


def test_ipv4_octet_limits_in_every_position():
    only = RedactionOptions(labels={Label.IP_ADDRESS})
    for position in range(4):
        for value in (
            "0",
            "1",
            "10",
            "99",
            "100",
            "199",
            "200",
            "249",
            "250",
            "255",
            "256",
            "999",
            "01",
            "00",
            "001",
        ):
            parts = ["192", "0", "2", "1"]
            parts[position] = value
            text = ".".join(parts)
            result = redact_structured(text, only)
            expected = int(value) <= 255 and str(int(value)) == value
            assert bool(result) == expected
            assert result.restore(result.redacted_text) == text
