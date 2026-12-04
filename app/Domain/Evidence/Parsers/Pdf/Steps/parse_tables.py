"""ParseTables: tables first, so their text is not read again as paragraphs.

Per page: ruled tables (Tables/ruled_grid.py) take the words inside their grid, then
aligned tables (Tables/aligned_columns.py) take their lines; every other line is left as a
"line" block for ParseHeadings and ParseParagraphs. Then all blocks are put in reading order
and a table at the end of a page is joined with one with the same columns at the top of the
next page (a repeated header row is dropped).
"""
from __future__ import annotations

from typing import Dict, List

from app.Domain.Evidence.Parsers.Pdf.pdf_parse_context import Block, PdfParseContext, make_lines
from app.Domain.Evidence.Parsers.Pdf.Tables.aligned_columns import find_aligned_tables
from app.Domain.Evidence.Parsers.Pdf.Tables.ruled_grid import find_grids, grid_table
from app.Domain.Evidence.Parsers.Pdf.Tables.table_rules import same_columns


class ParseTables:
    def handle(self, context: PdfParseContext) -> None:
        for page in context.layout.pages:
            words = [w for line in context.content_lines(page.number) for w in line.words]
            context.blocks.extend(self._page(page, words))
        context.blocks.sort(key=lambda b: (b.page, b.top, b.x0))
        context.blocks = self._join_over_pages(context.blocks)

    @staticmethod
    def _page(page, words) -> List[Block]:
        blocks: List[Block] = []
        left = list(words)
        for grid in find_grids(page.rules):
            inside = [w for w in left if grid.contains(w)]
            table = grid_table(grid, inside)
            if table:
                blocks.append(Block("table", page.number, grid.ys[0], grid.xs[0], table, pages=[page.number]))
                ids = {id(w) for w in inside}
                left = [w for w in left if id(w) not in ids]
        lines = make_lines(left, page.number)
        used = set()
        for first, last, table in find_aligned_tables(lines):
            blocks.append(Block("table", page.number, lines[first].top, lines[first].x0, table, pages=[page.number]))
            used.update(range(first, last + 1))
        blocks.extend(Block("line", page.number, l.top, l.x0, {"line": l})
                      for i, l in enumerate(lines) if i not in used)
        return blocks

    @staticmethod
    def _join_over_pages(blocks: List[Block]) -> List[Block]:
        def first_on_page(block: Block) -> bool:
            return next((b for b in blocks if b.page == block.page), None) is block

        def last_on_page(block: Block) -> bool:
            return [b for b in blocks if b.page == block.page][-1] is block

        out: List[Block] = []
        tail: Dict[int, Block] = {}                    # joined table -> its part on the latest page
        for block in blocks:
            previous = out[-1] if out else None
            if (block.kind == "table" and previous is not None and previous.kind == "table"
                    and block.page == previous.pages[-1] + 1 and same_columns(previous.data, block.data)
                    and first_on_page(block) and last_on_page(tail.get(id(previous), previous))):
                rows, bold = block.data["rows"], block.data.get("bold_rows", [])
                if rows and rows[0] == previous.data["rows"][0]:
                    rows, bold = rows[1:], bold[1:]    # the header row, repeated on the new page
                previous.data["rows"].extend(rows)
                previous.data.setdefault("bold_rows", []).extend(bold)
                previous.pages.append(block.page)
                tail[id(previous)] = block
                continue
            out.append(block)
        return out
