"""PdfEvidenceInputParser: a PDF into StructuredDocumentData, without AI and without packages.

    parsed = PdfEvidenceInputParser().parse(pdf_bytes, "EV-07.pdf")
    parsed.document          StructuredDocumentData (app/Domain/Evidence/Data/structured_document.py)
    parsed.assets            {"images/p4_1.png": bytes, "attachments/1_x.pdf": bytes, ...}

The order of the parse_* methods is fixed by EvidenceInputParser.parse(); each method here
runs one step class from Steps/ on the shared PdfParseContext. To change how one thing is
read (tables, headings, ...), change its step; to add one, add a step and a method to the
contract (Contracts/evidence_input_parser.py) and to every parser.

Reading the page itself (letters with position, size and font; lines; pictures; bookmarks;
embedded files) is pdf_layout.py, built on app/Support/Pdf/pdf_lite.py.
"""
from __future__ import annotations

import hashlib

from app.Domain.Evidence.Contracts.evidence_input_parser import EvidenceInputParser
from app.Domain.Evidence.Data.structured_document import PageData, ParsedEvidence, StructuredDocumentData
from app.Domain.Evidence.Parsers.Pdf.pdf_layout import read_layout
from app.Domain.Evidence.Parsers.Pdf.pdf_parse_context import PdfParseContext
from app.Domain.Evidence.Parsers.Pdf.Steps.parse_attachments import ParseAttachments
from app.Domain.Evidence.Parsers.Pdf.Steps.parse_headings import ParseHeadings
from app.Domain.Evidence.Parsers.Pdf.Steps.parse_form_fields import ParseFormFields
from app.Domain.Evidence.Parsers.Pdf.Steps.parse_images import ParseImages
from app.Domain.Evidence.Parsers.Pdf.Steps.parse_links import ParseLinks
from app.Domain.Evidence.Parsers.Pdf.Steps.parse_lists import ParseLists
from app.Domain.Evidence.Parsers.Pdf.Steps.parse_metadata import ParseMetadata
from app.Domain.Evidence.Parsers.Pdf.Steps.parse_paragraphs import ParseParagraphs
from app.Domain.Evidence.Parsers.Pdf.Steps.parse_repeated_lines import ParseRepeatedLines
from app.Domain.Evidence.Parsers.Pdf.Steps.parse_sections import ParseSections
from app.Domain.Evidence.Parsers.Pdf.Steps.parse_tables import ParseTables

PARSER = "kct-pdf-structure/1"


class PdfEvidenceInputParser(EvidenceInputParser):
    extensions = (".pdf",)

    def parse_nested(self, data: bytes, file_name: str, prefix: str, depth: int) -> ParsedEvidence:
        """A PDF inside a PDF: the same steps, its files under `prefix`."""
        context = self.start(data, file_name)
        context.prefix, context.depth = prefix, depth
        return self.run(context)

    def start(self, data: bytes, file_name: str) -> PdfParseContext:
        return PdfParseContext(data=data, name=file_name, layout=read_layout(data))

    def parse_metadata(self, context: PdfParseContext) -> None:
        ParseMetadata().handle(context)

    def parse_repeated_content(self, context: PdfParseContext) -> None:
        ParseRepeatedLines().handle(context)

    def parse_images(self, context: PdfParseContext) -> None:
        ParseImages().handle(context)

    def parse_tables(self, context: PdfParseContext) -> None:
        ParseTables().handle(context)

    def parse_headings(self, context: PdfParseContext) -> None:
        ParseHeadings().handle(context)

    def parse_lists(self, context: PdfParseContext) -> None:
        ParseLists().handle(context)

    def parse_paragraphs(self, context: PdfParseContext) -> None:
        ParseParagraphs().handle(context)

    def parse_sections(self, context: PdfParseContext) -> None:
        ParseSections().handle(context)

    def parse_links(self, context: PdfParseContext) -> None:
        ParseLinks().handle(context)

    def parse_form_fields(self, context: PdfParseContext) -> None:
        ParseFormFields().handle(context)

    def parse_attachments(self, context: PdfParseContext) -> None:
        ParseAttachments(self.parse_nested).handle(context)

    def finish(self, context: PdfParseContext) -> ParsedEvidence:
        for number in sorted(context.scanned):
            context.warnings.append(f"page {number}: no text layer (a scan or a picture); its text is only in the picture")
        pages = [PageData(number=p.number, width=p.width, height=p.height, words=len(p.words), images=len(p.images),
                          text_layer=p.number in context.with_text, scanned=p.number in context.scanned)
                 for p in context.layout.pages]
        document = StructuredDocumentData(
            parser=PARSER, file=context.name, kind="pdf", sha256=hashlib.sha256(context.data).hexdigest(),
            size_bytes=len(context.data), page_count=len(context.layout.pages), text_layer=bool(context.with_text),
            scanned_pages=sorted(context.scanned), metadata=context.metadata, outline=context.outline,
            sections_from=context.sections_from, pages=pages, repeated_lines=context.repeated_lines,
            repeated_images=context.repeated_images, sections=context.sections, links=context.links,
            form_fields=context.form_fields, attachments=context.attachments,
            warnings=context.warnings)
        return ParsedEvidence(document=document, assets=context.assets)
