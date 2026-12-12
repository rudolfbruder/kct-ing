"""DocumentSummariser: the summary columns, counted from the JSON over every attachment level."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tests.factories import DocxFactory, MsgFactory
from tests.factories.fake_email import Attachment, evidence_email
from tests.sample_pdf import sample_pdf
from tests.support import clean_settings, evidence_domain


class DocumentSummariserTest(unittest.TestCase):
    def setUp(self) -> None:
        folder = Path(tempfile.mkdtemp())
        settings = clean_settings(folder)
        settings.__enter__()
        self.addCleanup(settings.__exit__, None, None, None)
        self.evidence = evidence_domain(folder)

    def parse(self, path: str, data: bytes):
        self.evidence.storage.write(path, data)
        return self.evidence.parse_evidence.execute(path.split("/")[1], path).summary

    def test_email_with_a_screenshot_a_pdf_and_an_attached_email(self) -> None:
        summary = self.parse("IAM/KC-0472/EV-21.msg", MsgFactory().make())
        self.assertEqual((summary.domain, summary.kind, summary.title),
                         ("IAM", "email", "RE: Evidence request KC-0472 (SAMPLE)"))
        self.assertEqual((summary.sender, summary.sent_at), ("Anna Bak <anna.bak@example.com>", "2026-03-31T14:05:00Z"))
        self.assertEqual((summary.has_attachments, summary.attachment_count, summary.attachment_kinds),
                         (True, 2, ["email", "pdf"]))
        self.assertEqual((summary.image_count, summary.table_count, summary.not_parsed_count), (1, 1, 0))

    def test_unreadable_attachment_is_counted(self) -> None:
        email = evidence_email()
        email.attachments.append(Attachment("plan.vsdx", "application/octet-stream", b"\x00visio"))
        summary = self.parse("IAM/KC-1/EV-1.msg", MsgFactory().make(email))
        self.assertEqual((summary.not_parsed_count, summary.attachment_kinds), (1, ["email", "other", "pdf"]))

    def test_icons_of_embedded_files_are_not_pictures(self) -> None:
        summary = self.parse("IAM/KC-1/EV-14.docx", DocxFactory().make())
        # One screenshot in the Word file, and one in the embedded Word file (DocxFactory(embedded=False)).
        self.assertEqual(summary.image_count, 2)
        self.assertEqual((summary.kind, summary.field_count), ("word", 6))      # 3 controls, also in the inner Word file

    def test_pdf(self) -> None:
        summary = self.parse("IAM/KC-1/EV-07.pdf", sample_pdf())
        self.assertEqual((summary.kind, summary.part_count, summary.field_count), ("pdf", 4, 3))
        self.assertEqual(summary.attachment_kinds, ["pdf", "text"])


if __name__ == "__main__":
    unittest.main()
