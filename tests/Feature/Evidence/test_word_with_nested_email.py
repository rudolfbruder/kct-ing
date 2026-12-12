"""ParseEvidence on a Word document with an email embedded, which has a PDF and an email attached."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from app.Domain.Evidence.Enums import EvidenceKind, NotParsedReason
from tests.factories import DocxFactory
from tests.factories.fake_email import Attachment, approval_email, evidence_email
from tests.sample_pdf import plain_pdf
from tests.support import clean_settings, evidence_domain


class WordWithNestedEmailTest(unittest.TestCase):
    def setUp(self) -> None:
        folder = Path(tempfile.mkdtemp())
        self.folder = folder
        settings = clean_settings(folder)
        settings.__enter__()
        self.addCleanup(settings.__exit__, None, None, None)
        self.evidence = evidence_domain(folder)

        # Level 1: the email in the Word file. Level 2: its PDF and its forwarded approval.
        # Level 3: a PDF attached to that approval, which is saved but not opened.
        approval = approval_email()
        approval.attachments.append(Attachment("deep_SAMPLE.pdf", "application/pdf", plain_pdf(["Too deep."])))
        email = evidence_email()
        email.attachments[-1] = Attachment(message=approval)
        self.evidence.storage.write("IAM/KC-0472/EV-14.docx", DocxFactory(email=email).make())
        self.result = self.evidence.parse_evidence.execute("KC-0472", "IAM/KC-0472/EV-14.docx")

    def test_word_email_pdf_chain(self) -> None:
        attachments = {a.name: a for a in self.result.document.attachments}
        email = attachments["approval_SAMPLE.msg"]
        self.assertEqual((email.id, email.kind, email.parsed), ("a1", EvidenceKind.EMAIL, True))
        self.assertEqual(email.location.block, "body.b16")

        pdf = email.document.attachments[0]
        self.assertEqual((pdf.id, pdf.name, pdf.parsed), ("a1.a1", "CHG-881_SAMPLE.pdf", True))
        self.assertEqual(pdf.path, ["EV-14.docx", "approval_SAMPLE.msg", "CHG-881_SAMPLE.pdf"])
        self.assertEqual(pdf.source, "PDF 'CHG-881_SAMPLE.pdf' attached to the email "
                                     "'RE: Evidence request KC-0472 (SAMPLE)' (Anna Bak, 31.03.2026), "
                                     "which is embedded in EV-14.docx")

        deep = email.document.attachments[1].document.attachments[0]
        self.assertEqual((deep.id, deep.parsed, deep.reason_code), ("a1.a2.a1", False, NotParsedReason.TOO_DEEP))
        self.assertTrue((self.folder / "IAM" / "KC-0472" / "EV-14.structure" / deep.file).is_file())

    def test_every_embedded_form(self) -> None:
        by_name = {a.name: a for a in self.result.document.attachments}
        self.assertEqual((by_name["oleObject2.pdf"].kind, by_name["oleObject2.pdf"].parsed), (EvidenceKind.PDF, True))
        self.assertEqual(by_name["Microsoft_Word_Document1.docx"].document.kind, EvidenceKind.WORD)
        self.assertEqual(by_name["oleObject3.xls"].reason_code, NotParsedReason.OLD_OFFICE)
        self.assertEqual(by_name["access_policy.pdf"].reason, "linked file, not inside the document: "
                                                             "\\\\fileserver\\policies\\access_policy.pdf")


if __name__ == "__main__":
    unittest.main()
