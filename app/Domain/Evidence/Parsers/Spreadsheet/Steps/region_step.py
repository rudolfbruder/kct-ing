"""RegionStep: groups a sheet's filled cells into headings, grids and tables, top to bottom.

- An Excel table (Insert > Table) is a table block.
- Rows of cells close together are a grid; an empty row ends it. Forms are blocks of rows with
  empty rows between their sections, so this follows the author's layout and guesses nothing.
- A row whose only cell is bold, or merged over at least 3 columns, is a heading.
- An area of more than LONG_AREA_ROWS rows is a data export, not a form: a table block.
"""
from __future__ import annotations

from typing import Dict, List

from openpyxl.utils import get_column_letter, range_boundaries

from app.Domain.Evidence.Data.spreadsheet_document import (CellData, GridBlockData, SheetHeadingBlockData,
                                                           SheetTableBlockData, SheetTableRowData)
from app.Domain.Evidence.Parsers.Spreadsheet.sheet_context import Position, SheetContext, cell_ref

LONG_AREA_ROWS = 200        # more rows than any form: an export of data
KEPT_ROWS = 20              # data rows kept in the JSON; all rows go to tables/<block>.jsonl
HEADING_MAX_LENGTH = 100
HEADING_MIN_MERGED_COLUMNS = 3


class RegionStep:
    def read(self, context: SheetContext) -> None:
        for table in context.values.tables.values():
            self._excel_table(context, table.ref, table.displayName, table.headerRowCount)

        # The remaining cells by row, built once: a sheet can hold many thousand cells.
        by_row: Dict[int, Dict[Position, CellData]] = {}
        for position, cell in context.cells.items():
            by_row.setdefault(position[0], {})[position] = cell

        for area in self._areas(by_row):
            if len(area) > LONG_AREA_ROWS:
                self._long_area(context, area, by_row)
                continue
            self._form_area(context, area, by_row)

    # --- Excel tables and long areas ---

    def _excel_table(self, context: SheetContext, ref: str, name: str, header_rows) -> None:
        min_col, min_row, max_col, max_row = range_boundaries(ref)
        has_header = header_rows is None or header_rows > 0
        self._table(context, name, min_row, max_row, min_col, max_col, has_header)

    def _long_area(self, context: SheetContext, area: List[int], by_row: Dict[int, Dict[Position, CellData]]) -> None:
        columns = [column for row in area for (_, column) in by_row[row]]
        self._table(context, None, area[0], area[-1], min(columns), max(columns), has_header=True)

    @staticmethod
    def _table(context: SheetContext, name, min_row: int, max_row: int, min_col: int, max_col: int,
               has_header: bool) -> None:
        def texts(row: int) -> List[str]:
            return [context.all_cells[(row, c)].text if (row, c) in context.all_cells else ""
                    for c in range(min_col, max_col + 1)]

        for row in range(min_row, max_row + 1):
            for column in range(min_col, max_col + 1):
                context.take((row, column))

        first_data_row = min_row + 1 if has_header else min_row
        columns = texts(min_row) if has_header else [get_column_letter(c) for c in range(min_col, max_col + 1)]
        rows = [SheetTableRowData(row=row, cells=texts(row)) for row in range(first_data_row, max_row + 1)]
        block = SheetTableBlockData(id="", name=name, range=f"{cell_ref(min_row, min_col)}:{cell_ref(max_row, max_col)}",
                                    header_row=min_row, columns=columns, row_count=len(rows), rows=rows[:KEPT_ROWS])
        if len(rows) > KEPT_ROWS:
            context.full_rows[id(block)] = rows          # written to tables/<block id>.jsonl once the id is known
        context.add(block, (min_row, min_col))

    # --- Forms ---

    @staticmethod
    def _areas(by_row: Dict[int, Dict[Position, CellData]]) -> List[List[int]]:
        """The row numbers of the remaining cells, cut into runs of rows with no empty row between."""
        rows = sorted(by_row)
        areas: List[List[int]] = []
        for row in rows:
            if areas and row == areas[-1][-1] + 1:
                areas[-1].append(row)
                continue
            areas.append([row])
        return areas

    def _form_area(self, context: SheetContext, area: List[int], by_row: Dict[int, Dict[Position, CellData]]) -> None:
        grid: Dict[Position, CellData] = {}
        for row in area:
            on_row = by_row[row]
            heading = self._heading(context, on_row)
            if heading is None:
                grid.update(on_row)
                continue
            self._grid(context, grid)
            grid = {}
            position, cell = heading
            context.take(position)
            context.add(SheetHeadingBlockData(id="", ref=cell.ref, text=cell.text, merged=cell.merged), position)
        self._grid(context, grid)

    @staticmethod
    def _heading(context: SheetContext, on_row: Dict[Position, CellData]):
        """The row's only cell when it is a title: text, short, and bold or merged wide."""
        if len(on_row) != 1:
            return None
        position, cell = next(iter(on_row.items()))
        if not isinstance(cell.value, str) or len(cell.text) > HEADING_MAX_LENGTH or not cell.text.strip():
            return None
        merged_columns = 0
        if cell.merged:
            min_col, _, max_col, _ = range_boundaries(cell.merged)
            merged_columns = max_col - min_col + 1
        if cell.bold or merged_columns >= HEADING_MIN_MERGED_COLUMNS:
            return position, cell
        return None

    @staticmethod
    def _grid(context: SheetContext, cells: Dict[Position, CellData]) -> None:
        if not cells:
            return
        rows, columns = [], []
        for (row, column), cell in cells.items():
            rows.append(row)
            columns.append(column)
            if cell.merged:                               # a merged cell reaches further right and down
                _, _, max_col, max_row = range_boundaries(cell.merged)
                rows.append(max_row)
                columns.append(max_col)
        for position in cells:
            context.take(position)
        ordered = [cells[position] for position in sorted(cells)]
        top_left = (min(rows), min(columns))
        grid_range = f"{cell_ref(*top_left)}:{cell_ref(max(rows), max(columns))}"
        context.add(GridBlockData(id="", range=grid_range, cells=ordered), top_left)
