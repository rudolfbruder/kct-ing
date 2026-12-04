"""ParseRepeatedLines: running headers and footers ("Page 3 of 9", the company line).

A line near the top (7%) or bottom (7%) of a page, with space around it, at the same place
on at least 3 pages and on half of all pages, is listed once in repeated_lines and left out
of the sections. Digits are ignored when comparing, so "Page 1 of 4" and "Page 2 of 4" match.
"""
from __future__ import annotations

import re
from typing import Dict, List, Tuple

from app.Domain.Evidence.Data.structured_document import RepeatedLineData
from app.Domain.Evidence.Parsers.Pdf.pdf_parse_context import Line, PdfParseContext, plain


class ParseRepeatedLines:
    def handle(self, context: PdfParseContext) -> None:
        pages = context.layout.pages
        if len(pages) >= 3:
            heights = {p.number: p.height for p in pages}
            candidates: Dict[Tuple[str, int, str], List[Line]] = {}
            for number, page_lines in context.lines.items():
                for i, line in enumerate(page_lines):
                    zone = self._zone(line, i, page_lines, heights[number])
                    if zone:
                        key = (re.sub(r"\d+", "#", plain(line.text)), round(line.top / 4), zone)
                        candidates.setdefault(key, []).append(line)
            repeated = []
            for (_, _, zone), found in candidates.items():
                pages_seen = sorted({l.page for l in found})
                if len(pages_seen) >= 3 and len(pages_seen) * 2 >= len(pages):
                    context.furniture.update(id(l) for l in found)
                    texts = sorted({l.text for l in found})
                    repeated.append(RepeatedLineData(text=found[0].text if len(texts) == 1 else texts[0],
                                                     variants=len(texts), position=zone, pages=pages_seen))
            repeated.sort(key=lambda r: (r.position != "top", r.pages[0], r.text))
            context.repeated_lines = repeated
        context.with_text = {n for n in context.lines if context.content_lines(n)}

    @staticmethod
    def _zone(line: Line, index: int, page_lines: List[Line], height: float) -> str:
        if line.top <= 0.07 * height:
            below = page_lines[index + 1] if index + 1 < len(page_lines) else None
            if below is not None and below.top - line.bottom < 1.5 * line.size:
                return ""                    # text right below it: part of the content
            return "top"
        if line.bottom >= 0.93 * height:
            above = page_lines[index - 1] if index else None
            if above is not None and line.top - above.bottom < 1.5 * line.size:
                return ""
            return "bottom"
        return ""
