"""SheetContext: what the steps share while one sheet is parsed.

The steps take filled cells out of `cells` as they put them into blocks (`take`), so every cell
ends up in exactly one block and the coverage can count what was captured. Blocks are added with
their top-left position; the parser sorts them into reading order and gives them ids at the end.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from openpyxl.utils import get_column_letter

from app.Domain.Evidence.Data.spreadsheet_document import CellData, SheetImageBlockData
from app.Domain.Evidence.Data.structured_document import FoundAttachmentData
from app.Domain.Evidence.Parsers.Spreadsheet.workbook_package import WorkbookPackage
from app.Domain.Evidence.Services.picture_blocks import PictureBlocks

Position = Tuple[int, int]                     # (row, column), both from 1 as in Excel
READABLE_FORMATS = {"png", "jpeg", "jpg", "gif", "bmp", "tiff", "tif", "webp"}


@dataclass
class Tally:
    """Counts for the coverage, over the whole workbook."""
    cells: int = 0
    captured: int = 0
    images: int = 0
    unreadable_images: int = 0
    in_cell_images: int = 0
    embedded_files: int = 0
    charts: int = 0
    not_understood: List[str] = field(default_factory=list)

    def not_read(self, what: str) -> None:
        if what not in self.not_understood:
            self.not_understood.append(what)


@dataclass
class SheetContext:
    package: WorkbookPackage
    part: str                                  # "xl/worksheets/sheet1.xml"
    name: str                                  # "Review"
    index: int                                 # 1 = the first sheet
    folder: str                                # output folder prefix of the document
    values: object                             # the openpyxl sheet with saved values
    formulas: object                           # the same sheet with formulas
    assets: Dict[str, bytes]
    found: List[FoundAttachmentData]
    warnings: List[str]
    tally: Tally
    pictures: PictureBlocks
    cells: Dict[Position, CellData] = field(default_factory=dict)        # filled cells not in a block yet
    all_cells: Dict[Position, CellData] = field(default_factory=dict)    # every filled cell, for labels and tables
    placed: List[Tuple[Position, object]] = field(default_factory=list)  # (top-left, block)
    full_rows: Dict[int, list] = field(default_factory=dict)             # id(table block) -> every data row
    picture_count: int = 0
    _xml: object = None

    @property
    def xml_bytes(self) -> bytes:
        return self.package.read(self.part)

    @property
    def xml(self):
        """The sheet's own XML, parsed once and only when a step needs it."""
        if self._xml is None:
            self._xml = self.package.xml(self.part)
        return self._xml

    def add(self, block, position: Position) -> None:
        self.placed.append((position, block))

    def take(self, position: Position) -> Optional[CellData]:
        """Take a filled cell out of the cells still to place, and count it as captured."""
        cell = self.cells.pop(position, None)
        if cell is not None:
            self.tally.captured += 1
        return cell

    def label_left_of(self, position: Position) -> Optional[str]:
        """The nearest text to the left on the same row: the label of a value, a checkbox or a dropdown."""
        row, column = position
        for left in range(column - 1, 0, -1):
            cell = self.all_cells.get((row, left))
            if cell is not None and isinstance(cell.value, str) and cell.text.strip():
                return cell.text.strip()
        return None

    def picture(self, data: bytes, extension: str, anchor: Optional[str], alt_text: Optional[str] = None,
                in_cell: bool = False, icon: bool = False, cropped: bool = False) -> SheetImageBlockData:
        """Save a picture next to the JSON and make its block. Icons are not counted as pictures."""
        self.picture_count += 1
        image_format = extension.lower().lstrip(".") or "bin"
        file = f"{self.folder}images/s{self.index}_{self.picture_count}.{image_format}"
        self.assets[file] = data
        readable = image_format in READABLE_FORMATS
        width, height = self.pictures.size(data) if readable else (None, None)
        if not icon:
            self.tally.images += 1
            self.tally.unreadable_images += 0 if readable else 1
            self.tally.in_cell_images += 1 if in_cell else 0
        return SheetImageBlockData(id="", file=file, sha256=self.pictures.block(data, file).sha256,
                                   format=image_format, width=width, height=height, anchor=anchor,
                                   alt_text=alt_text or None, in_cell=in_cell, readable=readable, icon=icon,
                                   cropped=cropped)


def cell_ref(row: int, column: int) -> str:
    return f"{get_column_letter(column)}{row}"


def anchor_of(element) -> Tuple[Optional[Position], Optional[str]]:
    """The top-left position and the "B17:H32" range of a drawing anchor (from / to, zero-based in the XML)."""
    from app.Domain.Evidence.Parsers.Spreadsheet.workbook_package import first

    start = first(element, "from")
    if start is None:
        return None, None
    top_left = _point(start)
    end = first(element, "to")
    if end is None:
        return top_left, cell_ref(*top_left)
    bottom_right = _point(end)
    if bottom_right == top_left:
        return top_left, cell_ref(*top_left)
    return top_left, f"{cell_ref(*top_left)}:{cell_ref(*bottom_right)}"


def _point(element) -> Position:
    from app.Domain.Evidence.Parsers.Spreadsheet.workbook_package import first

    return int(first(element, "row").text) + 1, int(first(element, "col").text) + 1
