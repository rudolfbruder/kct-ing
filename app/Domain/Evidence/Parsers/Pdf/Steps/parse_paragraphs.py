"""ParseParagraphs: the lines left after tables and headings, joined into paragraphs.

A new paragraph starts on a new page, after a gap bigger than 0.8 times the letter size,
when the letter size changes, or after any other block (a table, a picture, a heading).
"""
from __future__ import annotations

from typing import List

from app.Domain.Evidence.Parsers.Pdf.pdf_parse_context import Block, Line, PdfParseContext, bbox


class ParseParagraphs:
    def handle(self, context: PdfParseContext) -> None:
        out: List[Block] = []
        paragraph: List[Line] = []

        def flush() -> None:
            if paragraph:
                lines = list(paragraph)
                x0 = min(l.x0 for l in lines)
                out.append(Block("paragraph", lines[0].page, lines[0].top, x0, {
                    "text": "\n".join(l.text for l in lines),
                    "bbox": bbox(x0, lines[0].top, max(l.x1 for l in lines), lines[-1].bottom)}))
                paragraph.clear()

        for block in context.blocks:
            if block.kind != "line":
                flush()
                out.append(block)
                continue
            line: Line = block.data["line"]
            if paragraph:
                previous = paragraph[-1]
                if (line.page != previous.page or line.top - previous.bottom > 0.8 * max(line.size, previous.size)
                        or abs(line.size - previous.size) > 1):
                    flush()
            paragraph.append(line)
        flush()
        context.blocks = out
