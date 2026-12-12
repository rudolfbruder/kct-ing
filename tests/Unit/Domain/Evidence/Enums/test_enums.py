"""The enum values are part of the JSON contract; every value has a label for people."""
from __future__ import annotations

import unittest

from app.Domain.Evidence.Enums import AttachmentLocationKind, BlockType, EvidenceKind, NotParsedReason, PartKind


class EnumsTest(unittest.TestCase):
    def test_values_are_the_strings_in_the_json(self) -> None:
        self.assertEqual(EvidenceKind("email"), EvidenceKind.EMAIL)
        self.assertEqual(BlockType.LIST_ITEM.value, "list_item")
        self.assertEqual(f"{PartKind.PAGE.value}", "page")

    def test_every_value_has_a_label(self) -> None:
        for enum in (EvidenceKind, BlockType, PartKind, AttachmentLocationKind, NotParsedReason):
            for member in enum:
                self.assertTrue(member.label(), f"{enum.__name__}.{member.name} has no label")

    def test_reason_labels_read_as_a_sentence(self) -> None:
        self.assertEqual(NotParsedReason.TOO_DEEP.label(),
                         "too deep: files inside attachments of attachments are not opened")


if __name__ == "__main__":
    unittest.main()
