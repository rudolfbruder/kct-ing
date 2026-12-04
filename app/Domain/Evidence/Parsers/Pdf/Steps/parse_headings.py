"""ParseHeadings: lines that are headings, with a level.

A line is a heading when its letters are 15% bigger than the body text, or when it is short
(one piece, at most 100 characters), all bold, and does not end in ":" "." ",". Three or more
bold lines in a row are a bold paragraph, not headings. Levels: bigger first, bold before
regular at the same size. A heading over two lines becomes one heading.
"""
from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

from app.Domain.Evidence.Parsers.Pdf.pdf_layout import r1
from app.Domain.Evidence.Parsers.Pdf.pdf_parse_context import Block, Line, PdfParseContext, bbox

Style = Tuple[float, bool]          # (size rounded to 0.5, bold)


def body_size(lines: List[Line]) -> float:
    """The letter size of most of the text."""
    sizes: Dict[float, int] = {}
    for line in lines:
        for word in line.words:
            key = round(word.size * 2) / 2
            sizes[key] = sizes.get(key, 0) + len(word.text)
    return max(sizes.items(), key=lambda item: (item[1], -item[0]))[0] if sizes else 10.0


def heading_style(line: Line, body: float) -> Optional[Style]:
    text = line.text.strip()
    if not re.search(r"[A-Za-z]", text) or len(text) > 150:
        return None
    if line.size >= body * 1.15:
        return round(line.size * 2) / 2, line.bold
    if line.bold and line.size >= body * 0.95 and len(text) <= 100 and not text.endswith((":", ".", ",")):
        if len(line.segments()) == 1:
            return round(line.size * 2) / 2, True
    return None


class ParseHeadings:
    def handle(self, context: PdfParseContext) -> None:
        body = context.body_size = body_size(context.content_lines())
        blocks = context.blocks
        styles: List[Optional[Style]] = [heading_style(b.data["line"], body) if b.kind == "line" else None
                                         for b in blocks]
        self._bold_paragraphs(blocks, styles, body)
        levels = sorted({s for s in styles if s}, key=lambda s: (-s[0], not s[1]))
        rank = {style: i + 1 for i, style in enumerate(levels)}

        out: List[Block] = []
        for block, style in zip(blocks, styles):
            if not style:
                out.append(block)
                continue
            line: Line = block.data["line"]
            last = out[-1] if out else None
            if (last is not None and last.kind == "heading" and last.data["style"] == style
                    and last.page == line.page and line.top - last.data["bottom"] < 0.8 * line.size):
                last.title += " " + line.text         # a heading over two lines
                last.data["bottom"] = line.bottom
                last.data["bbox"][2] = r1(max(last.data["bbox"][2], line.x1))
                last.data["bbox"][3] = r1(line.bottom)
                continue
            out.append(Block("heading", line.page, line.top, line.x0,
                             {"style": style, "bottom": line.bottom, "bbox": bbox(line.x0, line.top, line.x1, line.bottom)},
                             level=rank[style], title=line.text))
        context.blocks = out

    @staticmethod
    def _bold_paragraphs(blocks: List[Block], styles: List[Optional[Style]], body: float) -> None:
        for i in range(len(styles)):
            style = styles[i]
            if style and style[0] < body * 1.15:
                run = [i]
                j = i + 1
                while j < len(styles) and styles[j] == style and blocks[j].page == blocks[i].page:
                    run.append(j)
                    j += 1
                k = i - 1
                while k >= 0 and styles[k] == style and blocks[k].page == blocks[i].page:
                    run.append(k)
                    k -= 1
                if len(run) >= 3:
                    for index in run:
                        styles[index] = None
