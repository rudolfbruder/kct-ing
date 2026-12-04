"""ParseLists: bulleted and numbered lists, from the lines left after tables and headings.

A list item is a line that starts with a marker: a bullet (• ● ▪ ◦ · - – *) or a number or
letter with "." or ")" ("1.", "2)", "a.", "(b)", "iv."). The lines below it that have no marker,
start at least as far right as the item's text, and follow without a gap belong to the item
(a wrapped item). Items follow each other while the gap stays small and the kind of marker
(bullet or number) stays the same. An item that starts further right than the first one is
one level deeper. A list needs at least two items; a single numbered line stays a paragraph.
"""
from __future__ import annotations

import re
from typing import List, Optional, Tuple

from app.Domain.Evidence.Parsers.Pdf.pdf_parse_context import Block, Line, PdfParseContext, bbox

BULLETS = "•●▪◦·‣∙-–*"
MARKER = re.compile(r"^(?:([" + re.escape(BULLETS) + r"])|(\(?(?:\d{1,3}|[a-z]|[ivx]{1,5})[.)]))\s+(?=\S)",
                    re.IGNORECASE)
INDENT = 8.0            # points further right than the first item: one level deeper


def marker_of(line: Line) -> Optional[Tuple[str, bool]]:
    """(marker, ordered) when the line starts a list item."""
    found = MARKER.match(line.text)
    if not found:
        return None
    return (found.group(1), False) if found.group(1) else (found.group(2), True)


class ParseLists:
    def handle(self, context: PdfParseContext) -> None:
        blocks = context.blocks
        out: List[Block] = []
        i = 0
        while i < len(blocks):
            found = self._list_at(blocks, i)
            if found is None:
                out.append(blocks[i])
                i += 1
                continue
            block, end = found
            out.append(block)
            i = end
        context.blocks = out

    @staticmethod
    def _list_at(blocks: List[Block], start: int) -> Optional[Tuple[Block, int]]:
        """The list that starts at blocks[start], and the index after it; None when there is none."""
        if blocks[start].kind != "line":
            return None
        first: Line = blocks[start].data["line"]
        mark = marker_of(first)
        if mark is None:
            return None
        ordered = mark[1]
        items: List[dict] = []           # marker, lines, x0 of the marker, x0 of the text
        previous = None
        i = start
        while i < len(blocks) and blocks[i].kind == "line":
            line: Line = blocks[i].data["line"]
            if previous is not None and (line.page != previous.page
                                         or line.top - previous.bottom > 0.8 * max(line.size, previous.size)
                                         or abs(line.size - previous.size) > 1):
                break
            this = marker_of(line)
            if this is not None:
                if this[1] != ordered:
                    break
                text_x0 = line.words[1].x0 if len(line.words) > 1 else line.x0
                items.append({"marker": this[0], "lines": [line], "x0": line.x0, "text_x0": text_x0})
            elif items and line.x0 >= items[-1]["text_x0"] - 2:
                items[-1]["lines"].append(line)          # the item wraps onto this line
            else:
                break
            previous = line
            i += 1
        if len(items) < 2:
            return None
        base = min(item["x0"] for item in items)
        result = []
        for item in items:
            text = " ".join(l.text for l in item["lines"])
            text = MARKER.sub("", text, count=1).strip()
            level = 1 + int((item["x0"] - base) // INDENT)
            result.append({"marker": item["marker"], "text": text, "level": level})
        lines = [l for item in items for l in item["lines"]]
        x0 = min(l.x0 for l in lines)
        data = {"ordered": ordered, "items": result,
                "bbox": bbox(x0, lines[0].top, max(l.x1 for l in lines), lines[-1].bottom)}
        return Block("list", first.page, first.top, x0, data), i
