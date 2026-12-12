"""ContentFileTypeDetector: the content decides the kind, the name only when the content says nothing."""
from __future__ import annotations

import unittest

from app.Domain.Evidence.Enums import EvidenceKind
from app.Domain.Evidence.Services.content_file_type_detector import ContentFileTypeDetector
from tests.factories import DocxFactory, EmlFactory, MsgFactory
from tests.factories.images import png
from tests.factories.ole import ole_file
from tests.sample_pdf import plain_pdf


class ContentFileTypeDetectorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.detect = ContentFileTypeDetector().detect

    def test_each_kind_from_its_content(self) -> None:
        self.assertEqual(self.detect(plain_pdf(["x"]), "a.pdf"), EvidenceKind.PDF)
        self.assertEqual(self.detect(DocxFactory(embedded=False).make(), "a.docx"), EvidenceKind.WORD)
        self.assertEqual(self.detect(MsgFactory().make(), "a.msg"), EvidenceKind.EMAIL)
        self.assertEqual(self.detect(EmlFactory().make(), "a.eml"), EvidenceKind.EMAIL)
        self.assertEqual(self.detect(png(), "a.png"), EvidenceKind.IMAGE)

    def test_a_wrong_extension_does_not_matter(self) -> None:
        self.assertEqual(self.detect(plain_pdf(["x"]), "ticket.docx"), EvidenceKind.PDF)
        self.assertEqual(self.detect(MsgFactory().make(), "attachment"), EvidenceKind.EMAIL)

    def test_ole_files_by_their_streams(self) -> None:
        self.assertEqual(self.detect(ole_file({"Workbook": b"x"}), "a.bin"), EvidenceKind.OLD_OFFICE)
        self.assertEqual(self.detect(ole_file({"EncryptedPackage": b"x", "EncryptionInfo": b"x"}), "a.docx"),
                         EvidenceKind.ENCRYPTED)

    def test_the_name_decides_only_without_a_signature(self) -> None:
        self.assertEqual(self.detect(b"user;role\njdoe;Admin\n", "users.csv"), EvidenceKind.TEXT)
        self.assertEqual(self.detect(b"\x00\x01binary", "plan.vsdx"), EvidenceKind.OTHER)


if __name__ == "__main__":
    unittest.main()
