"""ParseLinks: web links, with the words they sit on and the section and block they are in.

Runs after ParseSections, so every link can name its section key and block id (the block
whose box holds the middle of the link). Links inside the document (to another page) are not
web links and are left out by pdf_layout.py.
"""
from __future__ import annotations

from typing import Optional

from app.Domain.Evidence.Data.structured_document import LinkData
from app.Domain.Evidence.Parsers.Pdf.pdf_parse_context import PdfParseContext, bbox


class ParseLinks:
    def handle(self, context: PdfParseContext) -> None:
        for page in context.layout.pages:
            for link in sorted(page.links, key=lambda l: (l.top, l.x0)):
                words = [w for w in page.words
                         if link.x0 - 1 <= w.middle_x <= link.x1 + 1 and link.top - 1 <= w.middle_y <= link.bottom + 1]
                words.sort(key=lambda w: (round(w.top), w.x0))
                context.links.append(LinkData(
                    uri=link.uri, page=page.number, text=" ".join(w.text for w in words),
                    bbox=bbox(link.x0, link.top, link.x1, link.bottom),
                    section=context.section_at(page.number, link.top),
                    block=self._block(context, page.number, (link.x0 + link.x1) / 2, (link.top + link.bottom) / 2)))

    @staticmethod
    def _block(context: PdfParseContext, page: int, x: float, y: float) -> Optional[str]:
        for section in context.sections.values():
            for block in section.blocks:
                x0, top, x1, bottom = block.bbox
                if block.page == page and x0 - 1 <= x <= x1 + 1 and top - 1 <= y <= bottom + 1:
                    return block.id
        return None
