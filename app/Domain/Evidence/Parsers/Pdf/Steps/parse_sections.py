"""ParseSections: the blocks grouped into sections, each a key in "sections".

From the PDF's bookmarks when it has them (the heading line a bookmark points to is the
section's title, not a block); else from the headings; else one section per page. Content
before the first section start is "front_matter". Keys come from the titles (Support/text.py:
"2. Access list" gives "2_access_list"; a second one gets "_2"). Block ids are "p<page>.b<n>",
counted per page in reading order.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from app.Domain.Evidence.Data.structured_document import (HeadingBlockData, ImageBlockData, ListBlockData,
                                                          ParagraphBlockData, SectionData, TableBlockData)
from app.Domain.Evidence.Parsers.Pdf.pdf_layout import Bookmark
from app.Domain.Evidence.Parsers.Pdf.pdf_parse_context import Block, PdfParseContext, plain
from app.Domain.Evidence.Parsers.Pdf.Tables.table_rules import has_header
from app.Support.text import slug, unique

Head = Tuple[int, float, str, int, str]          # page, top, title, level, source


class ParseSections:
    def handle(self, context: PdfParseContext) -> None:
        blocks = context.blocks
        marks = [b for b in context.layout.outline if b.page is not None and b.title]
        if marks:
            content, heads = self._from_bookmarks(blocks, marks)
            context.sections, context.sections_from = self._build(content, heads, context), "bookmarks"
        elif any(b.kind == "heading" for b in blocks):
            heads = [(b.page, b.top, b.title, b.level, "heading") for b in blocks if b.kind == "heading"]
            content = [b for b in blocks if b.kind != "heading"]
            context.sections, context.sections_from = self._build(content, heads, context), "headings"
        else:
            count = len(context.layout.pages)
            heads = [(n, 0.0, f"Page {n}", 1, "page") for n in range(1, count + 1)]
            context.sections = self._build(blocks, heads, context, keys=[f"page_{n}" for n in range(1, count + 1)])
            context.sections_from = "pages"

    @staticmethod
    def _from_bookmarks(blocks: List[Block], marks: List[Bookmark]):
        starts: List[Tuple[int, float, Bookmark]] = []
        matched = set()
        for mark in marks:
            top = mark.top if mark.top is not None else 0.0
            for block in blocks:            # the heading line that the bookmark points to
                text = block.title if block.kind == "heading" else block.data.get("text", "")
                if (block.kind in ("heading", "paragraph") and block.page == mark.page
                        and id(block) not in matched and plain(text) == plain(mark.title)
                        and block.top >= top - 25):
                    matched.add(id(block))
                    top = block.top
                    break
            starts.append((mark.page, top, mark))
        order = sorted(range(len(starts)), key=lambda i: (starts[i][0], starts[i][1], i))
        content = [b for b in blocks if id(b) not in matched]
        heads = [(starts[i][0], starts[i][1], starts[i][2].title, starts[i][2].level, "bookmark") for i in order]
        return content, heads

    def _build(self, content: List[Block], heads: List[Head], context: PdfParseContext,
               keys: Optional[List[str]] = None) -> Dict[str, SectionData]:
        groups: List[List[Block]] = [[] for _ in heads]
        front: List[Block] = []
        for block in content:
            position = (block.page, block.top + 0.5)
            index = -1
            for i, (page, top, *_rest) in enumerate(heads):
                if (page, top) <= position:
                    index = i
            (groups[index] if index >= 0 else front).append(block)
        sections: Dict[str, SectionData] = {}
        used: Dict[str, int] = {}
        counters: Dict[int, int] = {}
        if front:
            sections["front_matter"] = self._section("(before the first heading)", 0, None, "start",
                                                     front[0].page, front, counters)
            used["front_matter"] = 1
        stack: List[Tuple[int, str]] = []
        for i, (page, top, title, level, source) in enumerate(heads):
            key = keys[i] if keys else unique(slug(title), used)
            while stack and stack[-1][0] >= level:
                stack.pop()
            parent = stack[-1][1] if stack else None
            sections[key] = self._section(title, level, parent, source, page, groups[i], counters)
            context.section_starts.append((page, top, key))
            stack.append((level, key))
        return sections

    @staticmethod
    def _section(title: str, level: int, parent: Optional[str], source: str, page: int,
                 blocks: List[Block], counters: Dict[int, int]) -> SectionData:
        items = []
        pages = {page}
        for block in blocks:
            counters[block.page] = counters.get(block.page, 0) + 1
            common = {"id": f"p{block.page}.b{counters[block.page]}", "page": block.page}
            if block.kind == "heading":
                items.append(HeadingBlockData(**common, text=block.title, level=block.level, bbox=block.data["bbox"]))
            elif block.kind == "paragraph":
                items.append(ParagraphBlockData(**common, text=block.data["text"], bbox=block.data["bbox"]))
            elif block.kind == "list":
                items.append(ListBlockData(**common, **block.data))
            elif block.kind == "table":
                rows = block.data["rows"]
                header = rows[0] if has_header(block.data) else None
                items.append(TableBlockData(**common, pages=block.pages, bbox=block.data["bbox"],
                                            detected_by=block.data["detected_by"], columns=block.data["columns"],
                                            header=header, rows=rows[1:] if header else rows,
                                            column_edges=block.data["column_edges"]))
            else:
                items.append(ImageBlockData(**common, **block.data))
            pages.update(block.pages or [block.page])
        return SectionData(title=title, level=level, parent=parent, source=source,
                           pages=[min(pages), max(pages)], blocks=items)
