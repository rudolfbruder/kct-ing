"""ParseEvidence with files inside files: every attachment parsed by its own kind, two levels deep."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from app.Domain.Evidence.Enums import EvidenceKind, NotParsedReason
from tests.factories import MsgFactory
from tests.support import clean_settings, evidence_domain


class NestedAttachmentsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.folder = Path(tempfile.mkdtemp())
        settings = clean_settings(self.folder)
        settings.__enter__()
        self.addCleanup(settings.__exit__, None, None, None)
        self.evidence = evidence_domain(self.folder)

    def test_email_with_a_pdf_and_a_forwarded_email(self) -> None:
        self.evidence.storage.write("IAM/KC-0472/EV-21.msg", MsgFactory().make())
        result = self.evidence.parse_evidence.execute("KC-0472", "IAM/KC-0472/EV-21.msg")

        pdf, approval = result.document.attachments
        self.assertEqual((pdf.id, pdf.kind, pdf.parsed), ("a1", EvidenceKind.PDF, True))
        self.assertIn("CHG-881", pdf.document.blocks()[0].text)
        self.assertEqual(pdf.source, "PDF 'CHG-881_SAMPLE.pdf' attached to the email "
                                     "'RE: Evidence request KC-0472 (SAMPLE)' (Anna Bak, 31.03.2026)")

        # The forwarded approval is an email of its own, with its own sender, date and body.
        self.assertEqual((approval.id, approval.kind, approval.parsed), ("a2", EvidenceKind.EMAIL, True))
        self.assertEqual(approval.document.email.sender.name, "Mark Kral")
        self.assertEqual(approval.document.email.sent_at, "2026-03-30T09:12:00Z")
        self.assertIn("Approved.", " ".join(b.text for b in approval.document.blocks()))

        # Every file is saved next to the JSON.
        output = self.folder / "IAM" / "KC-0472" / "EV-21.structure"
        self.assertTrue((output / pdf.file).is_file())
        self.assertTrue((output / approval.file).is_file())
        self.assertTrue((output / "images" / "body_1.png").is_file())
        saved = json.loads((output / "structure.json").read_text())
        self.assertEqual(saved["attachments"][1]["document"]["email"]["from"]["name"], "Mark Kral")

    def test_evidence_map_of_the_case(self) -> None:
        self.evidence.storage.write("IAM/KC-0472/EV-21.msg", MsgFactory().make())
        self.evidence.storage.write("IAM/KC-0472/EV-22.eml", b"From: a@example.com\n\nnot parsed yet\n")
        self.evidence.parse_evidence.execute("KC-0472", "IAM/KC-0472/EV-21.msg")

        evidence_map = self.evidence.queries.evidence_map("IAM", "KC-0472")
        self.assertEqual([e.name for e in evidence_map.files], ["EV-21.msg", "EV-22.eml"])
        self.assertEqual([c.id for c in evidence_map.files[0].children], ["a1", "a2"])
        text = evidence_map.text()
        self.assertIn("Case IAM/KC-0472: 2 evidence files, 2 attachments", text)
        self.assertIn("a2  Approval: remove access of jdoe (CHG-881).msg", text)
        self.assertIn("email 'Approval: remove access of jdoe (CHG-881)' (Mark Kral, 30.03.2026)", text)
        self.assertIn("not parsed yet", text)

    def test_not_parsed_reason_is_in_the_map(self) -> None:
        email = MsgFactory()
        from tests.factories.fake_email import Attachment, evidence_email

        fake = evidence_email()
        fake.attachments.append(Attachment("plan.vsdx", "application/octet-stream", b"\x00visio"))
        self.evidence.storage.write("IAM/KC-1/EV-1.msg", email.make(fake))
        result = self.evidence.parse_evidence.execute("KC-1", "IAM/KC-1/EV-1.msg")
        visio = result.document.attachments[-1]
        self.assertEqual((visio.name, visio.reason_code), ("plan.vsdx", NotParsedReason.NO_PARSER))
        self.assertIn("plan.vsdx", self.evidence.queries.evidence_map("IAM", "KC-1").text())


if __name__ == "__main__":
    unittest.main()
