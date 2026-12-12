"""The evidence as text with addresses, and checking the assessment's citations against it.

Case IAM/KC-0472 holds a PDF and a Word file; the Word file has an email embedded, and the email
has a PDF attached (Word > email > PDF).
"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from app.Domain.Evidence.Enums import CitationStatus
from tests.factories import DocxFactory
from tests.sample_pdf import sample_pdf
from tests.support import clean_settings, evidence_domain


class CitationsTest(unittest.TestCase):
    def setUp(self) -> None:
        folder = Path(tempfile.mkdtemp())
        settings = clean_settings(folder)
        settings.__enter__()
        self.addCleanup(settings.__exit__, None, None, None)
        self.evidence = evidence_domain(folder)
        for name, data in [("EV-07.pdf", sample_pdf()), ("EV-14.docx", DocxFactory().make())]:
            self.evidence.storage.write(f"IAM/KC-0472/{name}", data)
            self.evidence.parse_evidence.execute("KC-0472", f"IAM/KC-0472/{name}")
        self.evidence.storage.write("IAM/KC-0472/EV-30.pdf", sample_pdf())          # not parsed yet

    def resolve(self, ref: str, quote: str):
        return self.evidence.queries.resolve("KC-0472", ref, quote)

    def test_text_with_addresses(self) -> None:
        text = self.evidence.queries.evidence_text("IAM", "KC-0472")
        self.assertIn("[p1.b8] table: User | Role | Approved by | Comment\n[p1.b8.r1] jdoe | Admin |", text)
        self.assertIn("[body.b12] field (checkbox): Review complete: checked", text)
        self.assertIn("=== EV-14.docx › a1: approval_SAMPLE.msg", text)          # the embedded email
        self.assertIn("[a1 › email.from] Mark Kral <mark.kral@example.com>", text)
        self.assertIn("[a5] access_policy.pdf: not parsed: linked file", text)
        self.assertIn("=== EV-30.pdf: not parsed yet", text)
        self.assertNotIn("icon", text)

    def test_verified_row_of_a_pdf_with_its_box(self) -> None:
        check = self.resolve("EV-07.pdf › p1.b8.r1", "jdoe | Admin | M. Smith")
        self.assertEqual(check.status, CitationStatus.VERIFIED)
        self.assertEqual(check.label, 'page 1, table "2. Access list", row 1')
        self.assertEqual((check.part, check.block), ("p1", "p1.b8"))
        self.assertEqual(len(check.bbox), 4)                                       # where to highlight it

    def test_wrong_quote(self) -> None:
        check = self.resolve("EV-07.pdf › p1.b8.r1", "jdoe | Viewer")
        self.assertEqual(check.status, CitationStatus.NOT_FOUND)
        self.assertTrue(check.text.startswith("jdoe | Admin"))                     # so the tester sees why

    def test_made_up_addresses(self) -> None:
        for ref, reason in [("EV-07.pdf › p9.b1", "has no part p9"),
                            ("EV-07.pdf › p1.b8.r40", "has rows r0 to r5"),
                            ("EV-99.pdf › p1.b1", "no parsed evidence file"),
                            ("EV-14.docx › a9 › body.b1", "has no attachment a9"),
                            ("EV-14.docx › a4 › body.b1", "was not parsed"),
                            ("EV-07.pdf › page 3", "is not a block")]:
            with self.subTest(ref):
                check = self.resolve(ref, "anything")
                self.assertEqual(check.status, CitationStatus.UNRESOLVABLE)
                self.assertIn(reason, check.reason)

    def test_nested_email_field_with_its_source(self) -> None:
        check = self.resolve("EV-14.docx › a1 › email.subject", "remove access of jdoe")
        self.assertEqual((check.status, check.label), (CitationStatus.VERIFIED, 'email header "Subject"'))
        self.assertEqual(check.source, "Email 'approval_SAMPLE.msg' embedded in EV-14.docx")

    def test_word_cell(self) -> None:
        check = self.resolve("EV-14.docx › body.b7.r1.c3", "Disabled")
        self.assertEqual(check.label, 'section "2. Users", table "SAP P01 users", row 1, column "Status"')
        self.assertIsNone(check.bbox)                                              # Word has no boxes


if __name__ == "__main__":
    unittest.main()
