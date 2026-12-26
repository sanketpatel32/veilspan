"""Tests for reversible redaction and placeholder restoration edge cases."""

from veilspan.models import Label, RedactionItem, RedactionResult


class TestReversibleRestore:
    def test_single_item_restore(self):
        item = RedactionItem(
            label=Label.GIVEN_NAME,
            original="Anna",
            placeholder="[GIVEN_NAME_1]",
            confidence=0.99,
            start=0,
            end=4,
        )
        res = RedactionResult("Anna", "[GIVEN_NAME_1]", [item])
        reply = "Hello [GIVEN_NAME_1], how can I assist you?"
        restored = res.restore(reply)
        assert restored == "Hello Anna, how can I assist you?"

    def test_multiple_items_and_repeated_occurrences(self):
        items = [
            RedactionItem(Label.GIVEN_NAME, "Anna", "[GIVEN_NAME_1]", 0.99, 0, 4),
            RedactionItem(Label.SURNAME, "Kovács", "[SURNAME_1]", 0.98, 5, 11),
            RedactionItem(Label.EMAIL, "anna@example.hu", "[EMAIL_1]", 0.99, 15, 30),
        ]
        res = RedactionResult("...", "...", items)
        reply = (
            "Dear [GIVEN_NAME_1] [SURNAME_1],\n"
            "We sent an email to [EMAIL_1]. Please verify, [GIVEN_NAME_1]!"
        )
        restored = res.restore(reply)
        expected = (
            "Dear Anna Kovács,\n"
            "We sent an email to anna@example.hu. Please verify, Anna!"
        )
        assert restored == expected

    def test_prefix_collision_safety(self):
        """Verify that [GIVEN_NAME_1] does NOT corrupt [GIVEN_NAME_10]."""
        items = [
            RedactionItem(Label.GIVEN_NAME, "Bob", "[GIVEN_NAME_1]", 0.9, 0, 3),
            RedactionItem(Label.GIVEN_NAME, "Bobby", "[GIVEN_NAME_10]", 0.9, 4, 9),
            RedactionItem(Label.GIVEN_NAME, "Bobcat", "[GIVEN_NAME_100]", 0.9, 10, 16),
        ]
        res = RedactionResult("...", "...", items)
        reply = "Users: [GIVEN_NAME_100], [GIVEN_NAME_10], and [GIVEN_NAME_1]."
        restored = res.restore(reply)
        # If naive prefix replacement occurred, [GIVEN_NAME_10] would become Bob0
        assert restored == "Users: Bobcat, Bobby, and Bob."

    def test_special_characters_in_original(self):
        """Original strings with regex metacharacters, backslashes, and dollar signs."""
        items = [
            RedactionItem(
                Label.STREET_NAME, r"C:\Windows\System32", "[STREET_NAME_1]", 0.9, 0, 20
            ),
            RedactionItem(
                Label.BANK_ACCOUNT,
                r"$100.00 (CAD) \1 \g<0>",
                "[BANK_ACCOUNT_1]",
                0.9,
                21,
                40,
            ),
        ]
        res = RedactionResult("...", "...", items)
        reply = "Files at [STREET_NAME_1] cost [BANK_ACCOUNT_1]."
        restored = res.restore(reply)
        assert restored == r"Files at C:\Windows\System32 cost $100.00 (CAD) \1 \g<0>."

    def test_empty_or_unchanged_reply(self):
        item = RedactionItem(Label.EMAIL, "a@b.com", "[EMAIL_1]", 0.9, 0, 7)
        res = RedactionResult("...", "...", [item])

        assert res.restore("") == ""
        assert res.restore("No placeholders here.") == "No placeholders here."

    def test_empty_items_result(self):
        res = RedactionResult("Hello", "Hello", [])
        assert res.restore("Reply text") == "Reply text"
