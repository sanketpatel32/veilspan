"""Only invented examples. Offsets refer to the input, including Unicode."""

import os
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from veilspan import Label, Redact, RedactionOptions, _presidio, redact_structured
from veilspan.client import _decode

AGES = RedactionOptions(labels={Label.AGE})
DATES = RedactionOptions(labels={Label.DATE})
WITH_STATISTICS = RedactionOptions(labels={Label.AGE}, include_age_statistics=True)


@pytest.mark.parametrize(
    ("example", "value"),
    [
        ("Applicant age: {}.", "42"),
        ("aged {}, signed in.", "29"),
        ("Her age, {}, is on file.", "64"),
        ("Your age, which is {}, was recorded.", "45"),
        ("The age of the participants was {}.", "39"),
        ("At any age, such as {}.", "56"),
        ("What is your age? {}", "29"),
        ("How old are you?\nAnswer: {}", "66"),
        ("What is your age?\r\n    - {}\r\nNext question", "39"),
        ("**Your age?**\n  {}", "27"),
        ("A male of {} years attended.", "52"),
        ("A\t{}\tfemale attended.", "31"),
        ("A child of {} months.", "14"),
        ("Activities for {}-year-olds", "12"),
        ("Students in the {} age group", "18"),
        ("The {} age bracket", "25–34"),
        ("I am a {} age female.", "26"),
        ("An {} aged participant", "80"),
        ("A {} **age** applicant", "48"),
        ("If you’re {} and considering a move...", "33"),
        ("I had just turned {} when we met.", "22"),
        ("I've just turned {}.", "thirty"),
        ("I am only {}.", "19"),
        ("Those who are {}.", "70"),
        ("Age (years): {}", "0"),
        ("Age (yrs.): {}", "73"),
        ("Age - {}", "31"),
        ("ageInMonths: {}", "144"),
        ("The baby is {} days old", "180"),
        ("She is {} years old", "two and a half"),
        ("A {}-year-old", "five-and-a-half"),
        ("They are {}.", "28"),
        ("Age at diagnosis: {}", "61"),
        ("Age/Sex: {}/F", "26"),
        ("Age: {}M", "58"),
        ("The child is {} years old", "6½"),
        ("She is {} years old.", "3.5"),
        ("A {}-year-old intern", "19"),
        ("A {}‑year‑old intern", "16"),
        ("An infant, {} months old", "8"),
        ("A {}-week-old baby", "3"),
        ("The newborn is {} days old", "12"),
        ("The infant is {} hours old", "36"),
        ("{} months old", "2 years and 4"),
        ("aged {} months", "9 years, 3"),
        ("{} years of age", "thirty-four"),
        ("Age is {}.", "one hundred and one"),
        ("Claimant is {} y/o", "80"),
        ("{}yo", "21"),
        ("{} y.o. woman", "32"),
        ("{} yrs old", "73"),
        ("Patient: {}F", "36"),
        ("Patient is a {}/M", "49"),
        ("She is a {} female.", "24"),
        ("She turned {} today.", "34"),
        ("He just turned {}.", "forty-two"),
        ("I'm turning {} tomorrow.", "thirty"),
        ("I’m {}.", "28"),
        ("In her early {}, she moved.", "30s"),
        ("In their late {}, they moved.", "twenties"),
        ("His {}th birthday", "80"),
        ("Ages {}.", "8–12"),
        ("ages {}.", "25-34"),
        ("Age group: {}", "25–34"),
        ("ages {} years", "30 to 45"),
        ("between {} years old", "16 and 18"),
        ("Age: {}", "65+"),
        ("AGE={}", "125"),
        ('{{"age": "{}"}}', "31"),
        ('{{"age_years": {}}}', "33"),
        ("**Age:** {}", "26"),
        ("**Age**: {}", "21"),
        ("**Age:**\n   - {}", "20"),
        ("| Age                 |              {}    |", "51"),
        ("person is **{}** years old", "51"),
        ("Age: {}", "٤٩"),
        ("İstanbul 🌿 age: {}", "22"),
    ],
)
def test_age(example, value):
    text = "🌿 " + example.format(value)
    result = redact_structured(text)
    assert [(i.label, i.original) for i in result] == [(Label.AGE, value)]
    assert result.redacted_text == "🌿 " + example.format("[AGE_1]")
    assert result.restore(result.redacted_text) == text
    item = result.items[0]
    assert text[item.start : item.end] == value


@pytest.mark.parametrize(
    "text",
    [
        "Build 42 loaded 75 files in 12 seconds.",
        "My age is unknown.",
        "We have 14 years of experience.",
        "The baby slept for 3 hours.",
        "Invoice aging bucket: 30-60 days past due.",
        "The 10-year-old legacy billing service retires Friday.",
        "The 3-year-old car needs repairs.",
        "The wine is 10 years old.",
        "Domain age: 6 years.",
        "Password age: 45 days.",
        "Cache entry age 120s exceeded ttl=60s",
        "Cache-Control: max-age=60, s-maxage=30",
        "Strict-Transport-Security: max-age=120",
        "INFO duration_age=42s",
        "Average age: 57",
        "The average age of participants was 43.",
        "Only one age group took part.",
        "The median age of 29 held steady.",
        "A woman of 15 years of experience will lead.",
        "The policy is valid for 12 years.",
        "What is your age?\n  2. What is your postal code?",
        "What is your age?\r\n3) Occupation",
        "I had just turned 12 pages.",
        "You're 20 minutes late.",
        "I am only 30% done.",
        "Payment terms: Net 30. Pay within 24 hours.",
        "The quote is $35,000 with 12% interest.",
        "Measurements: 33-26-35; size: 42",
        "There is a 30-day notice period.",
        "Assists: 4. Defensive stops: 23.",
        "Review the case in 12-15 minutes.",
        "Age? 2025-06-23.",
        "Cache age? 29 days.",
        "Age: 842",
        "Age: -2",
        "Age: 3.14",
        "Age: 2024-08-15",
        "Age: 02/24/1995",
        "Age: 16:30",
        "Age: 25%",
        "Age: 1024 bytes.",
        "Age: 10 seconds",
        "Age: 20-200",
        "999-year-old archive.",
        "I am 20 minutes late.",
        "She is 12,000 miles away.",
        "They turned 12 pages.",
        "Storage: 50M, temperature 42F.",
        "Get 100 rows with age > 21.",
        "The Stone Age was long ago.",
        "Aged cheddar, aged 24 months.",
        "A 55-year repayment plan.",
        "She joined in the 1990s.",
        "Check dosage: 45 mg, page: 7.",
        "age_value: 31",
        "Age: [AGE_1].",
    ],
)
def test_age_controls(text):
    assert not redact_structured(text, AGES)


@pytest.mark.parametrize(
    ("template", "value"),
    [
        ("The average age of participants was {}.", "34"),
        ("An average age of {} suggests a younger group.", "28"),
        ("The mean age of our patients is {} years.", "42.75"),
        ("Median age: {} years old.", "61"),
        ("**Average age:** {} years", "45.5"),
        ("Avg. age = {}", "53"),
        ('{{"mean_age":"{}"}}', "32.25"),
    ],
)
def test_explicit_age_statistics_are_opt_in(template, value):
    text = "🌿 " + template.format(value)
    assert not redact_structured(text, AGES)
    r = redact_structured(text, WITH_STATISTICS)
    assert r.redacted_text == "🌿 " + template.format("[AGE_1]")
    assert r.items[0].original == text[slice(*r.items[0].span)] == value
    assert r.restore(r.redacted_text) == text


def test_statistics_do_not_replace_personal_ages_or_other_columns():
    text = "ID,Mean age,Age,Median age,Score\r\n1,33.75,19,31,22\r\n"
    assert redact_structured(text, AGES).redacted_text == text.replace("19", "[AGE_1]")
    r = redact_structured(text, WITH_STATISTICS)
    assert [i.original for i in r] == ["33.75", "19", "31"]
    assert r.restore(r.redacted_text) == text


def test_statistic_and_personal_age_can_have_the_same_value():
    text = "Mean age: 37. Age: 37. Payment: 37%."
    assert redact_structured(text, AGES).redacted_text == (
        "Mean age: 37. Age: [AGE_1]. Payment: 37%."
    )
    r = redact_structured(text, WITH_STATISTICS)
    assert r.redacted_text == "Mean age: [AGE_1]. Age: [AGE_1]. Payment: 37%."
    assert r.restore(r.redacted_text) == text
    assert not redact_structured(
        text, RedactionOptions(labels={Label.EMAIL}, include_age_statistics=True)
    )
    with pytest.raises(TypeError, match="include_age_statistics"):
        RedactionOptions(include_age_statistics="no")


@pytest.mark.parametrize(
    "text",
    [
        "Loan amount: $42,000. Claim amount: 420.",
        "Time leading the team: 24 years. Experience: 24 years.",
        "Measurements: 33-26-35. Defensive stops: 22.",
        "Warranty period of 24 years from installation.",
        "Report within 24 hours. Payment terms: Net 30.",
        "The inspection was conducted on a 25, with no damage.",
        "Pay 20% on delivery. Bounce rate: 30%.",
        "Repeat within 20-30 minutes. Give 30-day notice.",
        "Gender: 52% male, 48% female. Size: 48.",
        "Average file age: 48 days. Cache average age: 21.",
        "Average age: 20%. Mean age: 4 minutes.",
        "Mean age: 138. Age: 3.14. Median age: 2024-12-31.",
    ],
)
def test_non_ages_stay_visible_with_statistics_enabled(text):
    assert not redact_structured(text, WITH_STATISTICS)


def test_analyzer_uses_statistics_setting_for_age_units():
    text = "Mean age: 37 years"
    start = text.index("37")
    analyzer = Mock()
    analyzer.analyze.return_value = [
        SimpleNamespace(start=start, end=len(text), entity_type="DATE_TIME", score=0.8)
    ]
    plain = next(_presidio.analyze(analyzer, text))
    assert (plain.label, plain.end) == (Label.DATE, len(text))
    stats = next(_presidio.analyze(analyzer, text, include_age_statistics=True))
    assert (stats.label, stats.end) == (Label.AGE, start + 2)


def test_statistics_in_client_and_high_recall_without_starting_a_model():
    text = "Median age: 41 years and 2 children."
    client = Mock()
    client.default_options = RedactionOptions(include_age_statistics=True)
    client._analyzer.analyze.return_value = [
        SimpleNamespace(start=12, end=20, entity_type="DATE_TIME", score=0.8)
    ]

    def request(method, params, detect_local):
        detect_local()
        return {"structuredContent": {"redacted": text, "items": []}}

    client._request.side_effect = request
    both = RedactionOptions(high_recall=True, include_age_statistics=True)
    for options in (None, both):
        r = Redact.redaction(client, text, options)
        assert r.redacted_text == "Median age: [AGE_1] years and 2 children."
        assert r.restore(r.redacted_text) == text
    assert not Redact.redaction(client, text, AGES)


@pytest.mark.parametrize("sep", [",", "|", "\t"])
def test_table_column_and_end(sep):
    text = (
        "Row,Age,Count\r\n1,42,7\r\n2,0,8\r\n3,unknown,9\r\n4,45,10\r\n\r\n5,27,3"
    ).replace(",", sep)
    result = redact_structured(text, AGES)
    assert [i.original for i in result] == ["42", "0", "45"]
    assert result.restore(result.redacted_text) == text


def test_csv_quoted_comma_does_not_shift_age_column():
    text = 'Name,Age,Count\r\n"Sample, ""A""","29",37\r\n"Sample, B",38,71'
    result = redact_structured(text, AGES)
    assert result.redacted_text == text.replace("29", "[AGE_1]").replace(
        "38", "[AGE_2]"
    )
    assert result.restore(result.redacted_text) == text


def test_header_allows_one_spacer_but_does_not_resume_after_data():
    text = "ID, Age, Height\r\n\r\n8, 45, 158\r\n9, 58, 161\r\n\r\n10, 24, 123"
    result = redact_structured(text, AGES)
    assert [i.original for i in result] == ["45", "58"]
    assert result.restore(result.redacted_text) == text
    assert not redact_structured("Item, Age\n\n\nPrice, 19", AGES)


def _with_cli_name(suffix, options=AGES, last_label="SURNAME"):
    data = {
        "redacted": "[GIVEN_NAME_1] [LAST_1]" + suffix,
        "items": [
            {
                "label": "GIVEN_NAME",
                "original": "Anya",
                "placeholder": "[GIVEN_NAME_1]",
                "confidence": 0.94,
            },
            {
                "label": last_label,
                "original": "Sample",
                "placeholder": "[LAST_1]",
                "confidence": 0.95,
            },
        ],
    }
    return _decode("Anya Sample" + suffix, data, options)


@pytest.mark.parametrize(
    "suffix", [", 31", ", 31.\r\n", ", 31, has applied.", ", 31, who works here."]
)
def test_model_name_gives_age_context_even_with_a_filter(suffix):
    result = _with_cli_name(suffix)
    assert result.redacted_text == "Anya Sample" + suffix.replace("31", "[AGE_1]")
    assert result.restore(result.redacted_text) == result.original_text
    assert _with_cli_name(suffix, RedactionOptions()).redacted_text.startswith(
        "[GIVEN_NAME_1] [SURNAME_1], [AGE_1]"
    )
    assert not _with_cli_name(suffix, last_label="CITY")
    assert not _with_cli_name(suffix, DATES)
    assert not redact_structured("Anya Sample" + suffix, AGES)


@pytest.mark.parametrize(
    "suffix",
    [
        ", 45 South Road",
        ", 31,000",
        ", 31.50",
        ", 1970",
        ", 34%",
        ", 10/12",
        ", 22 items",
        ", 22, 24, 26",
    ],
)
def test_name_does_not_turn_unrelated_numbers_into_ages(suffix):
    assert not _with_cli_name(suffix)


def test_model_name_in_a_score_table():
    from veilspan._ages import age_after_name

    text = "Name, Score\r\nAnya Sample, 31\r\n"
    assert age_after_name(text, text.index(", 31")) is None
    text = "Name, Score\r\n\r\nAnya Sample, 31\r\n"
    assert age_after_name(text, text.index(", 31")) == (
        text.index("31"),
        text.index("31") + 2,
    )


def test_list_of_ages_and_unrelated_count():
    text = "Ages 6, 8, and 12. A parent aged 34 and 2 children."
    result = redact_structured(text, AGES)
    assert [i.original for i in result] == ["6", "8", "12", "34"]
    assert result.restore(result.redacted_text) == text


def test_clinical_shorthand_requires_context():
    text = "45F presented with pain."
    assert not redact_structured(text, AGES)
    result = redact_structured(text, RedactionOptions(profile="healthcare"))
    assert result.redacted_text == "[AGE_1]F presented with pain."
    result = redact_structured("Triage: 34/M", RedactionOptions(profile="healthcare"))
    assert result.redacted_text == "Triage: [AGE_1]/M"


def test_age_filter_and_repeated_value():
    text = "[AGE_1] She is 33 years old. Age: 33. Born in 1992."
    r = redact_structured(text, AGES)
    assert (
        r.redacted_text
        == "[AGE_1] She is [AGE_2] years old. Age: [AGE_2]. Born in 1992."
    )
    assert r.restore(r.redacted_text) == text
    assert redact_structured(text, DATES).redacted_text == text.replace(
        "1992", "[DATE_1]"
    )


@pytest.mark.parametrize(
    ("context", "date"),
    [
        ("DOB: ", "1991-04-17"),
        ("d.o.b. ", "07/22/1988"),
        ("Date of birth: ", "14 October 1976"),
        ("Date of birth: ", "29/02/00"),
        ("Birthdate=", "12.04.94"),
        ("DOB: ", "30.04.1990"),
        ("DOB: ", "2000.02.29"),
        ("DOB: ", "19911231"),
        ("DOB: ", "13051999"),
        ("Birthday is on ", "February 29"),
        ("Born on ", "the 4th of July"),
        ("Born on ", "May 5th"),
        ("Born on ", "3 Sep"),
        ("Birthday: ", "2/29"),
        ("Date_of_birth: ", "07/1995"),
        ("Birth year: ", "1991"),
        ("Born in ", "July 1998"),
        ("Year of birth: ", "2002"),
        ("**DOB:** ", "29 Feb 00"),
        ("Her date of birth is ", "April 14, 1997"),
    ],
)
def test_birth_date_context(context, date):
    text = context + date + "."
    r = redact_structured(text)
    assert r.redacted_text == context + "[DATE_1]."
    assert r.items[0].original == date
    assert r.restore(r.redacted_text) == text


@pytest.mark.parametrize(
    "text",
    [
        "DOB: 02/29/01",
        "DOB: 1900.02.29",
        "DOB: 2001-02-29",
        "DOB: 2024-13-55",
        "Birthday: 31/04",
        "Birthday: Feb 30",
        "Born on April 31, 2001",
        "Born 20021340",
        "Birth year: 19999",
        "DOB: 2000-01/22",
        "Release 3.14.21 on July 7",
        "The ratio is 2/3 and the year 1992",
        "A 3/4-inch fitting",
        "Invoice 20001231",
    ],
)
def test_invalid_and_ambiguous_birth_dates(text):
    assert not redact_structured(text, DATES)


def test_analyzer_age_units_never_trim_other_values():
    text = "35 years old on January 9, 2003"
    analyzer = Mock()
    analyzer.analyze.return_value = [
        SimpleNamespace(start=0, end=end, entity_type="DATE_TIME", score=0.8)
        for end in (12, len(text))
    ]
    assert [(s.label, s.end) for s in _presidio.analyze(analyzer, text)] == [
        (Label.AGE, 2),
        (Label.DATE, len(text)),
    ]


@pytest.mark.skipif(not os.environ.get("VEILSPAN_LIVE"), reason="requires CLI")
def test_client_ages():
    text = "I am 35 years old."
    with Redact() as client:
        for extra in (
            (False, True) if os.environ.get("VEILSPAN_HIGH_RECALL") else (False,)
        ):
            result = client.redaction(text, RedactionOptions(high_recall=extra))
            assert result.redacted_text == "I am [AGE_1] years old."
            assert result.restore(result.redacted_text) == text
