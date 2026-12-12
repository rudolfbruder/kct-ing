"""Workbook cells in the text for the assessment, and checking citations of them (Review!C11)."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from app.Domain.Evidence.Enums import CitationStatus
from tests.factories import XlsxFactory
from tests.support import clean_settings, evidence_domain


class SpreadsheetCitationsTest(unittest.TestCase):
    def setUp(self) -> None:
        folder = Path(tempfile.mkdtemp())
        settings = clean_settings(folder)
        settings.__enter__()
        self.addCleanup(settings.__exit__, None, None, None)
        self.evidence = evidence_domain(folder)
        self.evidence.storage.write("IAM/KC-0472/EV-12.xlsx", XlsxFactory().make())
        self.evidence.parse_evidence.execute("KC-0472", "IAM/KC-0472/EV-12.xlsx")

    def resolve(self, ref: str, quote: str):
        return self.evidence.queries.resolve("KC-0472", ref, quote)

    def test_text_with_cell_addresses(self) -> None:
        text = self.evidence.queries.evidence_text("IAM", "KC-0472")
        self.assertIn("=== EV-12.xlsx: Excel, 4 sheets (1 hidden)", text)
        self.assertIn("[Review!A3] Control owner: | [Review!C3:F3] J. Novak", text)
        self.assertIn("[Review!C11] 1 exception {fill #FF0000; comment by M. Kral: See the approval email.}", text)
        self.assertIn("[s1.b9] checkbox at Review!B14: Review complete: checked", text)
        self.assertIn("[Users!A2:D2] jdoe | Admin | Disabled | 31.03.2026", text)
        self.assertIn("280 more rows in tables/s3.b1.jsonl, not shown: cite them as Export!A<row>:C<row>", text)
        self.assertIn("--- sheet Lookup (hidden)", text)
        self.assertIn("=== EV-12.xlsx › a1: approval_SAMPLE.msg", text)              # the embedded email

    def test_verified_cell_with_its_label(self) -> None:
        check = self.resolve("EV-12.xlsx › Review!C11", "1 exception")
        self.assertEqual((check.status, check.label, check.cell, check.part),
                         (CitationStatus.VERIFIED, 'sheet "Review", cell C11 (row "Result:")', "Review!C11", "Review"))

    def test_merged_cell_answers_for_its_whole_range(self) -> None:
        self.assertEqual(self.resolve("EV-12.xlsx › Review!E3", "J. Novak").status, CitationStatus.VERIFIED)

    def test_table_cell_and_row(self) -> None:
        cell = self.resolve("EV-12.xlsx › Users!C2", "Disabled")
        self.assertEqual(cell.label, 'sheet "Users", table "Users", row 2, column "Status"')
        row = self.resolve("EV-12.xlsx › Users!A3:D3", "cnaa | Operator | Active")
        self.assertEqual((row.status, row.label), (CitationStatus.VERIFIED, 'sheet "Users", table "Users", row 3'))

    def test_row_beyond_the_first_20_is_read_from_the_rows_file(self) -> None:
        check = self.resolve("EV-12.xlsx › Export!A250:C250", "user249")
        self.assertEqual((check.status, check.text.split(" | ")[0]), (CitationStatus.VERIFIED, "user249"))

    def test_blocks_and_nested_email(self) -> None:
        self.assertEqual(self.resolve("EV-12.xlsx › s1.b6", "Approved by CISO").label,
                         'sheet "Review", text box at G10:I12')
        nested = self.resolve("EV-12.xlsx › a1 › email.subject", "remove access of jdoe")
        self.assertEqual(nested.status, CitationStatus.VERIFIED)
        self.assertIn("embedded in EV-12.xlsx (sheet Review, cells H11:I13)", nested.source)

    def test_wrong_quote_and_places_that_do_not_exist(self) -> None:
        wrong = self.resolve("EV-12.xlsx › Review!C11", "no exceptions")
        self.assertEqual((wrong.status, wrong.text), (CitationStatus.NOT_FOUND, "1 exception"))
        outside = self.resolve("EV-12.xlsx › Review!Z999", "x")
        self.assertEqual(outside.status, CitationStatus.UNRESOLVABLE)
        self.assertIn("outside the used range", outside.reason)
        self.assertIn("has no sheet 'Nope'", self.resolve("EV-12.xlsx › Nope!A1", "x").reason)
        with mock.patch("app.Domain.Evidence.Services.sheet_units.MAX_RANGE_CELLS", 100):
            self.assertIn("cite at most 100", self.resolve("EV-12.xlsx › Export!A1:C301", "x").reason)


if __name__ == "__main__":
    unittest.main()
