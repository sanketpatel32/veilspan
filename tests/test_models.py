"""Tests for data models, enums, options, and results."""

import pytest

from veilspan.models import (
    ALL_LABELS,
    DEFAULT_LABELS,
    Label,
    RedactionItem,
    RedactionOptions,
    RedactionResult,
)


class TestLabelEnum:
    def test_all_labels_exist(self):
        assert ALL_LABELS == frozenset(Label)
        assert {
            Label.DATE,
            Label.PERSON,
            Label.MEDICAL_RECORD_NUMBER,
            Label.STREET_ADDRESS,
        } <= ALL_LABELS
        assert Label.GIVEN_NAME in ALL_LABELS
        assert Label.SURNAME in ALL_LABELS
        assert Label.EMAIL in ALL_LABELS
        assert Label.CREDIT_CARD in ALL_LABELS
        assert Label.BANK_ACCOUNT in ALL_LABELS
        assert Label.IMEI in ALL_LABELS
        assert Label.ORG in ALL_LABELS

    def test_default_labels_excludes_org(self):
        assert Label.ORG not in DEFAULT_LABELS
        assert DEFAULT_LABELS == ALL_LABELS - {Label.ORG}
        assert Label.GIVEN_NAME in DEFAULT_LABELS
        assert Label.IMEI in DEFAULT_LABELS

    def test_label_properties(self):
        assert Label.GIVEN_NAME.category == "name"
        assert Label.EMAIL.category == "contact"
        assert Label.CREDIT_CARD.category == "finance"
        assert Label.IMEI.category == "id"
        assert Label.STREET_NAME.category == "address"
        assert Label.ORG.category == "org"

        assert Label.GIVEN_NAME.display_name == "Given Name"
        assert Label.CREDIT_CARD.display_name == "Credit Card"

        assert Label.IMEI.is_deterministic_only is True
        assert Label.EMAIL.is_deterministic_only is False

    def test_from_str_coercion(self):
        assert Label.from_str("given_name") == Label.GIVEN_NAME
        assert Label.from_str("Given Name") == Label.GIVEN_NAME
        assert Label.from_str("credit-card") == Label.CREDIT_CARD
        assert Label.from_str(Label.EMAIL) == Label.EMAIL

        with pytest.raises(ValueError, match="Unknown label 'UNKNOWN_LABEL'"):
            Label.from_str("UNKNOWN_LABEL")


class TestRedactionItem:
    def test_item_properties(self):
        item = RedactionItem(
            label=Label.EMAIL,
            original="alice@example.com",
            placeholder="[EMAIL_1]",
            confidence=0.98,
            start=10,
            end=27,
        )
        assert item.span == (10, 27)
        d = item.to_dict()
        assert d["label"] == "EMAIL"
        assert d["original"] == "alice@example.com"
        assert d["placeholder"] == "[EMAIL_1]"
        assert d["confidence"] == 0.98
        assert d["start"] == 10
        assert d["end"] == 27

    def test_item_frozen(self):
        item = RedactionItem(
            label=Label.GIVEN_NAME,
            original="Bob",
            placeholder="[GIVEN_NAME_1]",
            confidence=0.95,
            start=0,
            end=3,
        )
        with pytest.raises((AttributeError, TypeError)):
            item.confidence = 0.5  # type: ignore


class TestRedactionOptions:
    def test_default_options(self):
        opts = RedactionOptions()
        assert opts.minimum_confidence == 0.6
        assert opts.labels == DEFAULT_LABELS
        assert opts.consistent_placeholders is True

    def test_custom_options_coercion(self):
        opts = RedactionOptions(
            minimum_confidence=0.75,
            labels=["email", "phone", Label.CREDIT_CARD],  # type: ignore
        )
        assert opts.minimum_confidence == 0.75
        assert opts.labels == frozenset({Label.EMAIL, Label.PHONE, Label.CREDIT_CARD})

    def test_invalid_options(self):
        with pytest.raises(
            ValueError, match="minimum_confidence must be between 0.0 and 1.0"
        ):
            RedactionOptions(minimum_confidence=1.5)

        with pytest.raises(
            ValueError, match="minimum_confidence must be between 0.0 and 1.0"
        ):
            RedactionOptions(minimum_confidence=-0.1)

        with pytest.raises(ValueError, match="organization"):
            RedactionOptions(labels=frozenset({Label.ORG}))


class TestRedactionResult:
    def test_result_properties(self):
        item = RedactionItem(
            label=Label.GIVEN_NAME,
            original="Anna",
            placeholder="[GIVEN_NAME_1]",
            confidence=0.99,
            start=5,
            end=9,
        )
        result = RedactionResult(
            original_text="Call Anna now",
            redacted_text="Call [GIVEN_NAME_1] now",
            items=[item],
        )
        assert len(result) == 1
        assert bool(result) is True
        assert list(result) == [item]
        d = result.to_dict()
        assert d["original_text"] == "Call Anna now"
        assert d["redacted_text"] == "Call [GIVEN_NAME_1] now"
        assert len(d["items"]) == 1

    def test_empty_result(self):
        result = RedactionResult(original_text="", redacted_text="", items=[])
        assert len(result) == 0
        assert bool(result) is False
