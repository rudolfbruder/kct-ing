"""AttachmentResolver: every found file is saved; it is parsed by its kind, or listed with the reason why not."""
from __future__ import annotations

import io
import unittest
from typing import List

from pypdf import PdfReader, PdfWriter

from app.Domain.Evidence.Contracts.evidence_input_parser import EvidenceInputParser
from app.Domain.Evidence.Data.structured_document import (
    AttachmentLocationData, FoundAttachmentData, ParsedEvidenceData, PartData, StructuredDocumentData)
from app.Domain.Evidence.Enums import AttachmentLocationKind, EvidenceKind, NotParsedReason, PartKind
from app.Domain.Evidence.Parsers.Pdf.pdf_evidence_input_parser import PdfEvidenceInputParser
from app.Domain.Evidence.Services.attachment_resolver import AttachmentResolver
from app.Domain.Evidence.Services.content_file_type_detector import ContentFileTypeDetector
from app.Domain.Evidence.Services.evidence_parsers import EvidenceParsers
from tests.factories.images import png
from tests.factories.ole import ole_file
from tests.sample_pdf import plain_pdf


def pdf_with(text: str, files: List[tuple] = ()) -> bytes:
    """A one-page PDF with the given (name, bytes) files embedded."""
    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(plain_pdf([text]))))
    for name, data in files:
        writer.add_attachment(name, data)
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def resolve(data: bytes, name: str = "EV-01.pdf", **limits) -> ParsedEvidenceData:
    parsers = EvidenceParsers([PdfEvidenceInputParser()])
    resolver = AttachmentResolver(parsers, ContentFileTypeDetector(), **limits)
    return resolver.resolve(PdfEvidenceInputParser().parse(data, name))


class AttachmentResolverTest(unittest.TestCase):
    def test_a_found_pdf_is_parsed_with_id_path_and_source(self) -> None:
        resolved = resolve(pdf_with("Main.", [("approval.pdf", pdf_with("Approved."))]))
        [approval] = resolved.document.attachments
        self.assertEqual((approval.id, approval.kind, approval.parsed), ("a1", EvidenceKind.PDF, True))
        self.assertEqual(approval.path, ["EV-01.pdf", "approval.pdf"])
        self.assertEqual(approval.source, "PDF 'approval.pdf' embedded in EV-01.pdf")
        self.assertIn("Approved.", approval.document.blocks()[0].text)
        self.assertTrue(resolved.assets[approval.file].startswith(b"%PDF"))

    def test_two_levels_are_parsed_and_the_third_is_only_saved(self) -> None:
        level_3 = pdf_with("Level 3.")
        level_2 = pdf_with("Level 2.", [("level3.pdf", level_3)])
        level_1 = pdf_with("Level 1.", [("level2.pdf", level_2)])
        resolved = resolve(pdf_with("Top.", [("level1.pdf", level_1)]))

        first = resolved.document.attachments[0]
        second = first.document.attachments[0]
        third = second.document.attachments[0]
        self.assertEqual((first.id, second.id, third.id), ("a1", "a1.a1", "a1.a1.a1"))
        self.assertEqual((first.parsed, second.parsed, third.parsed), (True, True, False))
        self.assertEqual(third.reason_code, NotParsedReason.TOO_DEEP)
        self.assertEqual(resolved.assets[third.file], level_3)                   # saved all the same
        self.assertEqual(second.source, "PDF 'level2.pdf' embedded in level1.pdf, which is embedded in EV-01.pdf")

    def test_reasons_for_not_parsing(self) -> None:
        files = [("screenshot.png", png()), ("notes.txt", b"plain notes"), ("old.xls", ole_file({"Workbook": b"x"})),
                 ("locked.docx", ole_file({"EncryptedPackage": b"x"})), ("broken.pdf", b"%PDF-1.4 not really")]
        reasons = {a.name: a.reason_code for a in resolve(pdf_with("Main.", files)).document.attachments}
        self.assertEqual(reasons, {"screenshot.png": NotParsedReason.PICTURE, "notes.txt": NotParsedReason.NO_PARSER,
                                   "old.xls": NotParsedReason.OLD_OFFICE, "locked.docx": NotParsedReason.ENCRYPTED,
                                   "broken.pdf": NotParsedReason.BROKEN})

    def test_a_file_bigger_than_the_limit_is_not_parsed(self) -> None:
        [big] = resolve(pdf_with("Main.", [("big.pdf", pdf_with("Big."))]), max_bytes=100).document.attachments
        self.assertEqual((big.parsed, big.reason_code), (False, NotParsedReason.TOO_BIG))

    def test_a_file_that_contains_itself_is_not_opened_again(self) -> None:
        resolver = AttachmentResolver(EvidenceParsers([_SelfContainingParser()]), _AlwaysPdf())
        parsed = _SelfContainingParser().parse(b"%PDF same bytes", "loop.pdf")
        [again] = resolver.resolve(parsed).document.attachments
        self.assertEqual(again.reason_code, NotParsedReason.SEEN_BEFORE)

    def test_a_linked_file_is_listed_with_its_path(self) -> None:
        location = AttachmentLocationData(kind=AttachmentLocationKind.WORD_LINKED, index=1,
                                          target="\\\\server\\share\\policy.pdf")
        parsed = _SelfContainingParser().parse(b"%PDF", "a.pdf")
        parsed.found = [FoundAttachmentData(name="policy.pdf", location=location)]
        [linked] = AttachmentResolver(EvidenceParsers([]), ContentFileTypeDetector()).resolve(parsed).document.attachments
        self.assertEqual((linked.file, linked.parsed, linked.reason_code), (None, False, NotParsedReason.LINKED))
        self.assertIn("\\\\server\\share\\policy.pdf", linked.reason)


class _AlwaysPdf(ContentFileTypeDetector):
    def detect(self, data: bytes, file_name: str) -> EvidenceKind:
        return EvidenceKind.PDF


class _SelfContainingParser(EvidenceInputParser):
    """A fake parser whose document holds an exact copy of itself."""
    kind = EvidenceKind.PDF
    extensions = (".pdf",)

    def parse(self, data: bytes, file_name: str, folder: str = "") -> ParsedEvidenceData:
        import hashlib

        document = StructuredDocumentData(kind=EvidenceKind.PDF, file=file_name, sha256=hashlib.sha256(data).hexdigest(),
                                          size_bytes=len(data), title=None, metadata={}, sections_from="parts",
                                          sections={}, parts=[PartData(id="p1", kind=PartKind.PAGE, blocks=[])])
        location = AttachmentLocationData(kind=AttachmentLocationKind.PDF_EMBEDDED, index=1)
        return ParsedEvidenceData(document=document, found=[FoundAttachmentData(name=file_name, data=data,
                                                                                location=location)])


if __name__ == "__main__":
    unittest.main()
