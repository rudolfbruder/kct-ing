"""ParseMetadata: the PDF's Info (title, author, ...), its bookmarks, and its lines per page."""
from __future__ import annotations

from app.Domain.Evidence.Data.structured_document import OutlineEntryData
from app.Domain.Evidence.Parsers.Pdf.pdf_parse_context import PdfParseContext, make_lines


class ParseMetadata:
    def handle(self, context: PdfParseContext) -> None:
        layout = context.layout
        context.metadata = dict(layout.info)
        context.outline = [OutlineEntryData(title=b.title, level=b.level, page=b.page) for b in layout.outline]
        context.lines = {page.number: make_lines(page.words, page.number) for page in layout.pages}
