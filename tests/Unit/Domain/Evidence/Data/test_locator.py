"""LocatorData: the address grammar the assessment writes and code reads."""
from __future__ import annotations

import unittest

from app.Domain.Evidence.Data.locator import LocatorData
from app.Domain.Evidence.Exceptions import InvalidLocator


class LocatorDataTest(unittest.TestCase):
    def test_cell_in_a_table_of_a_nested_pdf(self) -> None:
        locator = LocatorData.parse("EV-12.xlsx › a1.a1 › p2.b4.r3.c2")
        self.assertEqual((locator.file, locator.attachment, locator.unit), ("EV-12.xlsx", "a1.a1", "p2.b4.r3.c2"))
        self.assertEqual((locator.block_id, locator.row, locator.cell), ("p2.b4", 3, 2))
        self.assertEqual(str(locator), "EV-12.xlsx › a1.a1 › p2.b4.r3.c2")

    def test_the_evidence_file_itself_and_plain_separators(self) -> None:
        locator = LocatorData.parse("EV-07.pdf > p3.b5.r0")
        self.assertEqual((locator.attachment, locator.row, locator.cell), (None, 0, None))     # r0: the header row
        self.assertEqual(str(locator), "EV-07.pdf › p3.b5.r0")

    def test_email_fields_and_word_parts(self) -> None:
        self.assertEqual(LocatorData.parse("EV-21.msg › email.sent_at").email_field, "sent_at")
        self.assertEqual(LocatorData.parse("EV-14.docx › a1 › body.b14").block_id, "body.b14")
        self.assertEqual(LocatorData.parse("EV-14.docx › footer.b1").block_id, "footer.b1")

    def test_sheet_cells_and_ranges(self) -> None:
        cell = LocatorData.parse("EV-12.xlsx › Review!C11")
        self.assertEqual((cell.sheet, cell.cells, cell.block_id), ("Review", ("C11", "C11"), None))
        spaced = LocatorData.parse("EV-12.xlsx > 'Access list'!A3:E3")
        self.assertEqual((spaced.sheet, spaced.cells), ("Access list", ("A3", "E3")))
        self.assertEqual(str(spaced), "EV-12.xlsx › 'Access list'!A3:E3")
        nested = LocatorData.parse("EV-14.docx › a1 › Users!$B$7")             # $ as Excel writes it
        self.assertEqual((nested.attachment, nested.sheet, nested.cells), ("a1", "Users", ("B7", "B7")))
        self.assertEqual(LocatorData.parse("EV-12.xlsx › 'It''s'!A1").sheet, "It's")

    def test_workbook_blocks(self) -> None:
        picture = LocatorData.parse("EV-12.xlsx › s1.b6")
        self.assertEqual((picture.block_id, picture.sheet, picture.row), ("s1.b6", None, None))

    def test_bad_sheet_addresses(self) -> None:
        for text in ["EV-12.xlsx › Review!", "EV-12.xlsx › Review!11", "EV-12.xlsx › Access list!A1",
                     "EV-12.xlsx › s1", "EV-12.xlsx › s1.b2.r3"]:
            with self.subTest(text), self.assertRaises(InvalidLocator):
                LocatorData.parse(text)

    def test_bad_addresses(self) -> None:
        for text in ["EV-07.pdf", "EV-07.pdf › page 3", "EV-07.pdf › x1 › p1.b1", "EV-07.pdf › p3.b5.c2",
                     "EV-07.pdf › email.body", "a › b › c › p1.b1"]:
            with self.subTest(text), self.assertRaises(InvalidLocator):
                LocatorData.parse(text)


if __name__ == "__main__":
    unittest.main()
