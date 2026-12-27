import pytest

from veilspan._addresses import address_spans


@pytest.mark.parametrize(
    "address",
    [
        "123 Maple Street",
        "765 W. 43rd Avenue",
        "117 West End Rd",
        "255 Pine Road, Apt 7B",
        "15B O’Connor Lane",
        "100 Elm St. #209",
        "22-24 Rue des Arts Way",
        "501 5th Ave NW",
        "PO Box 345",
        "P.O. Box 4290",
        "19 Saint-Émile Road",
        "420 Oak Dr, Suite 3",
    ],
)
def test_street_line(address):
    text = f"🏠 Ship to {address}, Chicago, IL 60601."
    assert [text[a:b] for a, b in address_spans(text)] == [address]


def test_distinct_lines():
    text = "From 9 East Close.\nTo 4 Main St."
    assert [text[a:b] for a, b in address_spans(text)] == ["9 East Close", "4 Main St"]


@pytest.mark.parametrize(
    "text",
    [
        "Meet me on Main Street.",
        "1.5 West St",
        "1 Main\nRoad",
        "June 1, 1980",
        "A494 Oak Street",
        "99 bottles of milk",
        "10 minutes away",
        "Apt 4",
        "1 " + "word " * 5000 + "Lane",
    ],
)
def test_not_an_address(text):
    assert not list(address_spans(text))


@pytest.mark.parametrize(
    ("text", "address"),
    [
        ('"street_address": "2 Rose Way, Bay City"', "2 Rose Way, Bay City"),
        (
            "Lives at 7 Garden Road, Boston, MA 02110 since June.",
            "7 Garden Road, Boston, MA 02110",
        ),
        (
            "**Address:** Unit 14, 2 North Way, Leah City, NY 10001\nPhone: unavailable",
            "Unit 14, 2 North Way, Leah City, NY 10001",
        ),
        (
            "Address: H.No. 842, Sample Nagar, 123456, Example City. Next.",
            "H.No. 842, Sample Nagar, 123456, Example City",
        ),
        (
            '{"address": "52 North Hills, Unit 90", "amount": 234}',
            "52 North Hills, Unit 90",
        ),
        (
            "Billing address is 16 Cherry Lane, Port City, FL 33100, Phone: pending.",
            "16 Cherry Lane, Port City, FL 33100",
        ),
        (
            "Address: 44 Rose Way, North Point | Note: pending",
            "44 Rose Way, North Point",
        ),
    ],
)
def test_address_field_stops_at_next_field(text, address):
    from veilspan import redact_structured

    result = redact_structured(text)
    assert result.items[0].original == address
    assert result.restore(result.redacted_text) == text


@pytest.mark.parametrize(
    "line",
    [
        "IP address: 192.0.2.5",
        "Email address: help@example.net",
        "Address: not provided",
        "Mac address: 11 23 45 AB CD EF",
        "Address: 1001\nError: waiting",
    ],
)
def test_field_guard(line):
    assert not list(address_spans(line))
