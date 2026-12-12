"""SheetUnits: finds a cell, a range or a block of a workbook, with its text and its label.

    units = SheetUnits()
    found, reason = units.find(workbook, LocatorData.parse("EV-12.xlsx › Review!C11"), rows)
    found.text                          "1 exception"
    units.label(workbook, locator)      'sheet "Review", cell C11 (row "Result:")'

A cell is looked up in the blocks of its sheet: a grid cell (a merged range answers for every
cell it covers), a heading, a dropdown or checkbox, or a table. Tables keep 20 rows in the JSON;
a cell of a later row is read from the table's rows file through `rows`, a function that reads
a file next to the JSON (EvidenceQueries passes it in). A cell inside the sheet's used range
that holds nothing has the text ""; a cell outside it does not exist.

The text of a unit is what AnchoredTextRenderer shows for it, so a quote copied from that text
is found again. A range is its rows, one per line, the filled cells joined with " | ".
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Tuple

from openpyxl.utils import get_column_letter, range_boundaries
from openpyxl.utils.cell import column_index_from_string, coordinate_from_string

from app.Domain.Evidence.Data.locator import LocatorData
from app.Domain.Evidence.Data.spreadsheet_document import SheetData, SpreadsheetDocumentData

CELL_SEPARATOR = " | "
MAX_RANGE_CELLS = 2000                       # a bigger range is not a citation, it is a dump

RowsReader = Callable[[str], bytes]          # rows file (relative to structure.json) -> its bytes
Position = Tuple[int, int]                   # (row, column), from 1


@dataclass
class SheetCell:
    """One cell as the units know it: its text and the block it belongs to."""
    text: str
    block: object                            # the grid, heading, field or table block
    column_name: Optional[str] = None        # tables: the column's name


class SheetUnits:
    def find(self, workbook: SpreadsheetDocumentData, locator: LocatorData,
             rows: Optional[RowsReader] = None) -> Tuple[Optional[Tuple[str, object, str]], str]:
        """(text, block, sheet name) of the unit, or None and the reason why it does not exist."""
        if locator.sheet is None:
            return self._block(workbook, locator)

        sheet = workbook.sheet(locator.sheet)
        if sheet is None:
            names = ", ".join(s.name for s in workbook.sheets)
            return None, f"{workbook.file} has no sheet {locator.sheet!r} (sheets: {names})"
        first, last = (_position(ref) for ref in locator.cells)
        if first[0] > last[0] or first[1] > last[1]:
            return None, f"{locator.unit} is not a range from top left to bottom right"
        if not _inside(sheet, first) or not _inside(sheet, last):
            return None, f"{locator.unit} is outside the used range of sheet {sheet.name!r} ({sheet.used_range or 'empty'})"

        lookup = _CellLookup(sheet, rows)
        if first == last:
            cell = lookup.cell(first)
            return (cell.text if cell else "", cell.block if cell else None, sheet.name), ""

        size = (last[0] - first[0] + 1) * (last[1] - first[1] + 1)
        if size > MAX_RANGE_CELLS:
            return None, f"{locator.unit} has {size} cells; cite at most {MAX_RANGE_CELLS} (one row, or a few)"
        lines = []
        for row in range(first[0], last[0] + 1):
            cells = [lookup.cell((row, column)) for column in range(first[1], last[1] + 1)]
            lines.append(_row_text(cells))
        return ("\n".join(line for line in lines if line), None, sheet.name), ""

    def label(self, workbook: SpreadsheetDocumentData, locator: LocatorData) -> str:
        """Where the unit is, in words: 'sheet "Review", cell C11 (row "Result:")'."""
        if locator.sheet is None:
            return self._block_label(workbook, locator.block_id)

        sheet = workbook.sheet(locator.sheet)
        first, last = (_position(ref) for ref in locator.cells)
        lookup = _CellLookup(sheet, None)
        cell = lookup.cell(first)
        pieces = [f'sheet "{sheet.name}"']
        if first != last:
            # A whole row of a table reads as that row; any other range as its cells.
            table = cell.block if cell is not None and cell.block.type == "table" else None
            if table is not None and first[0] == last[0] and lookup.cell(last) is not None \
                    and lookup.cell(last).block is table:
                row = "header row" if first[0] == table.header_row else f"row {first[0]}"
                return f'sheet "{sheet.name}", table "{table.name or table.range}", {row}'
            return f'sheet "{sheet.name}", cells {locator.cells[0]}:{locator.cells[1]}'
        if cell is not None and cell.block.type == "table":
            table = cell.block
            pieces.append(f'table "{table.name or table.range}"')
            pieces.append("header row" if first[0] == table.header_row else f"row {first[0]}")
            pieces.append(f'column "{cell.column_name}"' if cell.column_name else f"column {get_column_letter(first[1])}")
            return ", ".join(pieces)

        text = f"cell {locator.cells[0]}"
        row_label = _row_label(lookup, first)
        if row_label:
            text += f' (row "{row_label}")'
        pieces.append(text)
        return ", ".join(pieces)

    # --- Blocks of a workbook (s1.b6) ---

    @staticmethod
    def _block(workbook: SpreadsheetDocumentData, locator: LocatorData):
        block_id = locator.block_id
        if block_id is None or not block_id.startswith("s"):
            return None, f"a workbook has sheet cells (Review!C11) and blocks (s1.b6), not {locator.unit!r}"
        for sheet in workbook.sheets:
            block = next((b for b in sheet.blocks if b.id == block_id), None)
            if block is not None:
                return (sheet_block_text(block), block, sheet.name), ""
        return None, f"{workbook.file} has no block {block_id}"

    @staticmethod
    def _block_label(workbook: SpreadsheetDocumentData, block_id: str) -> str:
        for sheet in workbook.sheets:
            for block in sheet.blocks:
                if block.id != block_id:
                    continue
                place = getattr(block, "anchor", None) or getattr(block, "range", None) or getattr(block, "ref", "")
                kind = {"image": "picture", "textbox": "text box", "grid": "cells", "heading": "heading",
                        "table": "table", "field": "field"}[block.type]
                return f'sheet "{sheet.name}", {kind} at {place}'
        return block_id


# --- The text of each kind of workbook block (shared with the AnchoredTextRenderer) ---------------

def sheet_field_text(block) -> str:
    if block.checked is not None:
        return f"{block.label}: {'checked' if block.checked else 'not checked'}"
    return f"{block.label}: {block.value or ''}".rstrip()


def sheet_block_text(block) -> str:
    if block.type == "grid":
        return "\n".join(CELL_SEPARATOR.join(cell.text for cell in row) for row in grid_rows(block))
    if block.type == "table":
        return "\n".join([CELL_SEPARATOR.join(block.columns)] + [CELL_SEPARATOR.join(r.cells) for r in block.rows])
    if block.type == "field":
        return sheet_field_text(block)
    if block.type == "image":
        return block.alt_text or ""
    return block.text                                  # heading, text box


def grid_rows(block) -> List[list]:
    """The cells of a grid, row by row (Excel row order, then column order)."""
    rows: Dict[int, list] = {}
    for cell in block.cells:
        rows.setdefault(_position(cell.ref)[0], []).append(cell)
    return [rows[row] for row in sorted(rows)]


# --- Finding cells ---------------------------------------------------------------------------------

class _CellLookup:
    """Every cell of one sheet by position, built once per question."""

    def __init__(self, sheet: SheetData, rows: Optional[RowsReader]) -> None:
        self.rows = rows
        self.loaded: Dict[str, Dict[int, List[str]]] = {}     # rows file -> {row number: cells}, read once
        self.cells: Dict[Position, SheetCell] = {}
        self.tables = []
        for block in sheet.blocks:
            self._add(block)

    def _add(self, block) -> None:
        if block.type == "grid":
            for cell in block.cells:
                for position in _covered(cell.ref, cell.merged):
                    self.cells[position] = SheetCell(cell.text, block)
        elif block.type == "heading":
            for position in _covered(block.ref, block.merged):
                self.cells[position] = SheetCell(block.text, block)
        elif block.type == "field" and block.value is not None:      # a dropdown cell; checkboxes sit over cells
            self.cells[_position(block.ref)] = SheetCell(block.value, block)
        elif block.type == "table":
            self.tables.append(block)

    def cell(self, position: Position) -> Optional[SheetCell]:
        if position in self.cells:
            return self.cells[position]
        for table in self.tables:
            found = self._table_cell(table, position)
            if found is not None:
                return found
        return None

    def text(self, position: Position) -> str:
        cell = self.cell(position)
        return cell.text if cell else ""

    def _table_cell(self, table, position: Position) -> Optional[SheetCell]:
        min_col, min_row, max_col, max_row = range_boundaries(table.range)
        row, column = position
        if not (min_row <= row <= max_row and min_col <= column <= max_col):
            return None
        index = column - min_col
        name = table.columns[index] if index < len(table.columns) else None
        if row == table.header_row:
            return SheetCell(name or "", table, name)
        cells = self._table_row(table, row)
        text = cells[index] if cells is not None and index < len(cells) else ""
        return SheetCell(text, table, name)

    def _table_row(self, table, row: int) -> Optional[List[str]]:
        kept = next((r.cells for r in table.rows if r.row == row), None)
        if kept is not None or not table.rows_file or self.rows is None:
            return kept
        if table.rows_file not in self.loaded:
            # The rows file has one {"row": 250, "cells": [...]} per line.
            lines = self.rows(table.rows_file).decode("utf-8").splitlines()
            self.loaded[table.rows_file] = {record["row"]: record["cells"] for record in map(json.loads, lines)}
        return self.loaded[table.rows_file].get(row)


def _row_text(cells: List[Optional[SheetCell]]) -> str:
    """One row of a range. A table row keeps its empty cells, so it reads as the renderer shows it
    ("cnaa | Operator | Active | "); elsewhere only filled cells are joined."""
    blocks = {id(cell.block) for cell in cells if cell is not None}
    in_one_table = len(blocks) == 1 and all(cell is not None and cell.block.type == "table" for cell in cells)
    if in_one_table:
        return CELL_SEPARATOR.join(cell.text for cell in cells)
    return CELL_SEPARATOR.join(cell.text for cell in cells if cell is not None and cell.text)


def _position(ref: str) -> Position:
    letters, row = coordinate_from_string(ref)
    return row, column_index_from_string(letters)


def _covered(ref: str, merged: Optional[str]) -> List[Position]:
    """The positions a cell answers for: itself, or every cell of its merged range."""
    if not merged:
        return [_position(ref)]
    min_col, min_row, max_col, max_row = range_boundaries(merged)
    return [(row, column) for row in range(min_row, max_row + 1) for column in range(min_col, max_col + 1)]


def _inside(sheet: SheetData, position: Position) -> bool:
    if not sheet.used_range:
        return False
    min_col, min_row, max_col, max_row = range_boundaries(sheet.used_range)
    return min_row <= position[0] <= max_row and min_col <= position[1] <= max_col


def _row_label(lookup: _CellLookup, position: Position) -> Optional[str]:
    """The first text cell of the row, left of the cell: "Result:" for C11."""
    row, column = position
    for left in range(1, column):
        cell = lookup.cells.get((row, left))
        if cell is not None and cell.text.strip() and cell.block.type == "grid":
            return cell.text.strip()
    return None
