"""ParseEvidence on Excel workbooks: on their own, and inside an email (fake files only)."""
from __future__ import annotations

import json
import tempfile
from datetime import datetime, timezone
import unittest
from pathlib import Path

from app.Domain.Evidence.Enums import EvidenceKind, NotParsedReason
from tests.factories import EmlFactory, XlsxFactory
from tests.factories.fake_email import MARK, OPS, Attachment, FakeEmail, approval_email
from tests.factories.ole import ole_file
from tests.sample_pdf import plain_pdf
from tests.support import clean_settings, evidence_domain

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class SpreadsheetEvidenceTest(unittest.TestCase):
    def setUp(self) -> None:
        self.folder = Path(tempfile.mkdtemp())
        settings = clean_settings(self.folder)
        settings.__enter__()
        self.addCleanup(settings.__exit__, None, None, None)
        self.evidence = evidence_domain(self.folder)

    def test_workbook_with_an_embedded_email(self) -> None:
        self.evidence.storage.write("IAM/KC-0472/EV-12.xlsx", XlsxFactory().make())
        result = self.evidence.parse_evidence.execute("KC-0472", "IAM/KC-0472/EV-12.xlsx")
        workbook = result.document

        self.assertEqual(workbook.schema_, "kct.spreadsheet-structure/1")
        email = workbook.attachments[0]
        self.assertEqual((email.id, email.name, email.kind, email.parsed),
                         ("a1", "approval_SAMPLE.msg", EvidenceKind.EMAIL, True))
        self.assertEqual((email.location.sheet, email.location.anchor), ("Review", "H11:I13"))
        self.assertEqual(email.source, "Email 'approval_SAMPLE.msg' embedded in EV-12.xlsx (sheet Review, cells H11:I13)")

        # The JSON, the pictures and the long table are saved next to the workbook.
        output = self.folder / "IAM" / "KC-0472" / "EV-12.structure"
        saved = json.loads((output / "structure.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["schema"], "kct.spreadsheet-structure/1")
        self.assertEqual(len((output / "tables" / "s3.b1.jsonl").read_text(encoding="utf-8").splitlines()), 300)
        self.assertTrue((output / workbook.blocks("image")[0].file).is_file())

        summary = result.summary
        self.assertEqual((summary.kind, summary.part_count, summary.has_attachments, summary.attachment_kinds),
                         ("spreadsheet", 4, True, ["email"]))
        self.assertEqual((summary.table_count, summary.field_count), (2, 2))

    def test_results_and_map_read_workbooks_back(self) -> None:
        self.evidence.storage.write("IAM/KC-0472/EV-12.xlsx", XlsxFactory().make())
        self.evidence.parse_evidence.execute("KC-0472", "IAM/KC-0472/EV-12.xlsx")
        results = self.evidence.queries.results("KC-0472")
        self.assertEqual(results[0].document.schema_, "kct.spreadsheet-structure/1")
        text = self.evidence.queries.evidence_map("IAM", "KC-0472").text()
        self.assertIn("Excel, 4 sheets (1 hidden) 'Access review KC-0472 (SAMPLE)'", text)
        self.assertIn("a1  approval_SAMPLE.msg", text)

    def test_email_with_a_workbook_that_embeds_an_email(self) -> None:
        # Level 1: the workbook attached to the email. Level 2: the email embedded in the workbook.
        # Level 3: the PDF attached to that email: saved, not opened.
        inner = approval_email()
        inner.attachments.append(Attachment("CHG-881_SAMPLE.pdf", "application/pdf", plain_pdf(["Closed."])))
        outer = FakeEmail(subject="Evidence KC-0472 (SAMPLE)", sender=OPS, to=[MARK], cc=[],
                          sent_at=datetime(2026, 4, 1, 9, 0, tzinfo=timezone.utc), text="The review is attached.",
                          attachments=[Attachment("EV-12_access_review_SAMPLE.xlsx", XLSX, XlsxFactory(email=inner).make()),
                                       Attachment("EV-13_locked.xlsx", XLSX, ole_file({"EncryptedPackage": b"x"}))])
        self.evidence.storage.write("IAM/KC-0472/EV-20.eml", EmlFactory().make(outer))
        result = self.evidence.parse_evidence.execute("KC-0472", "IAM/KC-0472/EV-20.eml")

        workbook, locked = result.document.attachments
        self.assertEqual((workbook.kind, workbook.parsed, workbook.document.schema_),
                         (EvidenceKind.SPREADSHEET, True, "kct.spreadsheet-structure/1"))
        embedded = workbook.document.attachments[0]
        self.assertEqual((embedded.id, embedded.kind, embedded.parsed), ("a1.a1", EvidenceKind.EMAIL, True))
        self.assertEqual(embedded.path, ["EV-20.eml", "EV-12_access_review_SAMPLE.xlsx", "approval_SAMPLE.msg"])
        deep = embedded.document.attachments[0]
        self.assertEqual((deep.id, deep.parsed, deep.reason_code), ("a1.a1.a1", False, NotParsedReason.TOO_DEEP))

        # A workbook with a password is saved, and listed as not readable.
        self.assertEqual((locked.parsed, locked.reason_code), (False, NotParsedReason.ENCRYPTED))
        self.assertTrue((self.folder / "IAM" / "KC-0472" / "EV-20.structure" / locked.file).is_file())


if __name__ == "__main__":
    unittest.main()
