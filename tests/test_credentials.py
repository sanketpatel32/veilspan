"""Invented, nonfunctional values for log redaction."""

import pytest

from veilspan import Label, RedactionOptions, redact_structured

DEMO = "example_1234567890_not_a_real_value"


@pytest.mark.parametrize(
    ("template", "value", "label"),
    [
        ("export APP_API_KEY='{}'", DEMO, Label.API_KEY),
        ('{{"api_key":"{}"}}', DEMO, Label.API_KEY),
        ("X-API-Key: {}", DEMO, Label.API_KEY),
        ("**Client secret:** {}", DEMO, Label.API_KEY),
        ("https://example.org/?api_key={}&limit=7", DEMO, Label.API_KEY),
        ("Access Token: {}", DEMO, Label.AUTH_TOKEN),
        ("Authorization: Bearer {}", "JustAnExample", Label.AUTH_TOKEN),
        ("Authorization: Basic {}", "ExampleOnly==", Label.AUTH_TOKEN),
        ("Bearer {}.", DEMO, Label.AUTH_TOKEN),
        ("DB_PASSWORD={}", "invented!42", Label.PASSWORD),
        ("password={}", "fake&example23", Label.PASSWORD),
        ("PASSWORD='{}'", "$demo!4", Label.PASSWORD),
        ("password: '{}'", "phrase with spaces & punctuation!", Label.PASSWORD),
        ('{{"password":"{}"}}', r"fake\"quote\\slash", Label.PASSWORD),
        ("pwd: {}", "demo#value", Label.PASSWORD),
        ("passphrase = '{}'", "sample phrase", Label.PASSWORD),
        ("Demo {}.", "sk-proj-" + DEMO, Label.API_KEY),
        (
            "Connect to {}.",
            "postgresql://demo:fake@example.invalid:5432/test",
            Label.DATABASE_URI,
        ),
        ("Cache={}", "redis://:fake@example.invalid/0", Label.DATABASE_URI),
        ("Use '{}'", "mongodb+srv://demo:fake@example.invalid/app", Label.DATABASE_URI),
        ("Token = {}", "sample-" + "a" * 5000, Label.AUTH_TOKEN),
    ],
)
def test_complete_credential(template, value, label):
    text = "🌱 " + template.format(value)
    result = redact_structured(text)
    assert result.redacted_text == "🌱 " + template.format(f"[{label}_1]")
    assert [(i.original, i.label) for i in result] == [(value, label)]
    assert value not in repr(result)
    assert value not in repr(result.summary())
    assert result.restore(result.redacted_text) == text
    assert not redact_structured(result.redacted_text)
    assert label.category == "credential"


def test_multiline_key_and_filter():
    key = "-----BEGIN PRIVATE KEY-----\r\nonly an example!\r\n-----END PRIVATE KEY-----"
    text = f"Key {key}\nPassword: demo\nKey {key}"
    result = redact_structured(text, RedactionOptions(labels={Label.PRIVATE_KEY}))
    assert (
        result.redacted_text
        == "Key [PRIVATE_KEY_1]\nPassword: demo\nKey [PRIVATE_KEY_1]"
    )
    assert result.restore(result.redacted_text) == text
    assert not redact_structured(text, RedactionOptions(labels={Label.AGE}))


@pytest.mark.parametrize(
    "text",
    [
        "Learn basic arithmetic.",
        "The bearer certificate is ready.",
        "API key is required.",
        "Password is not set.",
        "Token is invalid.",
        "PASSWORD=********",
        "API_KEY=<redacted>",
        "password: [PASSWORD_1]",
        "API_KEY=$" + "{EXAMPLE}",
        "token=123",
        "tokens: 1234567",
        "token_count=123456",
        "password=os.getenv('EXAMPLE')",
        "api_key: YOUR_API_KEY_HERE",
        "redis://localhost:6379/0",
        "https://example.invalid/",
        "-----BEGIN PUBLIC KEY-----\nexample\n-----END PUBLIC KEY-----",
    ],
)
def test_ordinary_text_and_placeholders(text):
    assert not redact_structured(text)


def test_session_cookies_preserve_attributes_and_non_auth_values():
    headers = (
        'Cookie: theme=dark; sid=first.demo; __Host-session="second.demo"; lang=en\r\n'
        "Set-Cookie: JSESSIONID=first.demo; Path=/; Secure; HttpOnly\r\n"
        "X-Note: sid=public"
    )
    result = redact_structured(headers)
    assert result.redacted_text == (
        'Cookie: theme=dark; sid=[AUTH_TOKEN_1]; __Host-session="[AUTH_TOKEN_2]"; lang=en\r\n'
        "Set-Cookie: JSESSIONID=[AUTH_TOKEN_1]; Path=/; Secure; HttpOnly\r\n"
        "X-Note: sid=public"
    )
    assert result.restore(result.redacted_text) == headers
    assert not redact_structured(result.redacted_text)
    assert not redact_structured(headers, RedactionOptions(labels={Label.PASSWORD}))
    assert not redact_structured("Set-Cookie: theme=light; sid=attribute")
    assert not redact_structured("Cookie: sid=; lang=en")
