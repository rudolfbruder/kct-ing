"""TableStep: a Word table as a table block.

Merged cells: a cell spread over several columns gives its text once, then empty cells, so every
row has as many cells as the table has columns; a cell merged with the one above is empty. A
first row that is one cell over the whole width is the table's title, not a row. A table inside
a cell is read as text of that cell.
"""
from __future__ import annotations

from typing import List

from docx.oxml.ns import qn

from app.Domain.Evidence.Data.structured_document import TableBlockData, TableRowData
from app.Domain.Evidence.Parsers.Word.word_xml import attribute, find, find_all, text_of


class TableStep:
    def read(self, table) -> TableBlockData:
        rows = [self._row(row) for row in find_all(table, "./w:tr")]
        title = None
        if len(rows) > 1 and self._is_title_row(find_all(table, "./w:tr")[0], len(rows[1])):
            title, rows = rows[0][0], rows[1:]
        return TableBlockData(id="", title=title or None, rows=[TableRowData(id="", cells=cells) for cells in rows])

    def _row(self, row) -> List[str]:
        cells: List[str] = []
        for cell in find_all(row, "./w:tc"):
            properties = find(cell, "./w:tcPr")
            span = int(attribute(find(properties, "./w:gridSpan"), "w:val") or 1) if properties is not None else 1
            merged_with_above = properties is not None and self._continues_above(properties)
            text = "" if merged_with_above else " ".join(
                part for part in (text_of(p) for p in cell.iter(qn("w:p"))) if part)
            cells += [text] + [""] * (span - 1)
        return cells

    @staticmethod
    def _continues_above(properties) -> bool:
        merge = find(properties, "./w:vMerge")
        return merge is not None and attribute(merge, "w:val") in (None, "continue")

    @staticmethod
    def _is_title_row(row, columns: int) -> bool:
        cells = find_all(row, "./w:tc")
        if len(cells) != 1 or columns < 2:
            return False
        span = attribute(find(cells[0], "./w:tcPr/w:gridSpan"), "w:val")
        return span is not None and int(span) >= columns
