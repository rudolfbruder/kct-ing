"""SpreadsheetDocumentData: one Excel workbook as JSON (`kct.spreadsheet-structure/1`).

Excel evidence is mostly forms on a grid: labels next to values, merged cells, sections,
checkboxes, pasted screenshots and embedded files. The JSON keeps every filled cell with its
place and look, so a person or a model sees the layout, and nothing is guessed. Made by
SpreadsheetEvidenceInputParser without AI: the same file always gives the same JSON. Described
for people in docs/contracts/spreadsheet_structure.v1.md.

    workbook.sheets[0].blocks           what is on the first sheet, top to bottom
    workbook.sheet("Review")            one sheet by name
    workbook.blocks("image")            every picture of every sheet
    workbook.coverage                   what was captured, and what the parser could not read

The header (schema, kind, file, sha256, size_bytes, title, metadata, attachments, warnings) has
the same names and meaning as in `kct.evidence-structure/3`, so every evidence file is handled
alike. Block ids are "s<sheet>.b<n>": "s1.b3" is the 3rd block of the first sheet. Cells are
cited as "<sheet>!<cell>": "Review!C11".
"""
from __future__ import annotations

from typing import Dict, List, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field
from typing_extensions import Annotated

from app.Domain.Evidence.Enums import EvidenceKind, FieldControl

SPREADSHEET_SCHEMA = "kct.spreadsheet-structure/1"

CellValue = Union[bool, int, float, str, None]


class _Data(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --- Cells -------------------------------------------------------------------------------------

class CellCommentData(_Data):
    author: str
    text: str


class CellData(_Data):
    ref: str                                 # "C11"
    text: str                                # as Excel shows it: "31.03.2026", "25%"
    value: CellValue = None                  # typed: 0.25, true, "2026-03-31"; None for a formula never calculated
    number_format: Optional[str] = None      # only when `text` could not be made from it
    formula: Optional[str] = None            # "=C9-7"
    merged: Optional[str] = None             # "C3:F3", on the top-left cell of a merged range
    bold: Optional[bool] = None              # the style fields are only set when the cell has them
    fill: Optional[str] = None               # "#FF0000"
    color: Optional[str] = None              # font colour
    comment: Optional[CellCommentData] = None
    link: Optional[str] = None


# --- Blocks ------------------------------------------------------------------------------------

class SheetHeadingBlockData(_Data):
    id: str                                  # "s1.b1"
    type: Literal["heading"] = "heading"
    ref: str                                 # the cell holding the title
    text: str
    merged: Optional[str] = None


class GridBlockData(_Data):
    """Filled cells close together (a form, a list of labels and values), cut off by empty rows."""
    id: str
    type: Literal["grid"] = "grid"
    range: str                               # "A3:F6"
    cells: List[CellData]


class SheetTableRowData(_Data):
    row: int                                 # the Excel row number
    cells: List[str]                         # shown text, one per column of the table


class SheetTableBlockData(_Data):
    """An Excel table (Insert > Table), or an area too long to be a form (a data export)."""
    id: str
    type: Literal["table"] = "table"
    name: Optional[str] = None               # the Excel table's name
    range: str                               # "A1:D301", header row included
    header_row: int
    columns: List[str]                       # the header row's cells
    row_count: int                           # data rows, without the header row
    rows: List[SheetTableRowData]            # the first data rows (all of them when they are few)
    rows_file: Optional[str] = None          # every data row, one JSON object per line, when `rows` is cut


class SheetImageBlockData(_Data):
    id: str
    type: Literal["image"] = "image"
    file: str                                # relative to structure.json
    sha256: str                              # of the picture's bytes: the key of the image analysis
    format: str                              # "png", "jpeg", "emf", ...
    width: Optional[int] = None              # pixels, as stored (not as shown on the sheet)
    height: Optional[int] = None
    anchor: Optional[str] = None             # the cells it covers: "B17:H32", or one cell
    alt_text: Optional[str] = None
    in_cell: bool = False                    # placed inside a cell (Excel 365)
    readable: bool = True                    # False for EMF / WMF: a model cannot read them
    icon: bool = False                       # only the icon shown for an embedded file
    cropped: bool = False                    # cropped on the sheet; the file is the whole picture


class TextBoxBlockData(_Data):
    id: str
    type: Literal["textbox"] = "textbox"
    text: str
    anchor: Optional[str] = None


class SheetFieldBlockData(_Data):
    id: str
    type: Literal["field"] = "field"
    control: FieldControl                    # checkbox or dropdown
    label: str                               # the control's text, or the text to its left
    value: Optional[str] = None              # dropdowns: the chosen value
    checked: Optional[bool] = None           # checkboxes
    ref: str                                 # the cell it is in or over


SheetBlockData = Annotated[Union[SheetHeadingBlockData, GridBlockData, SheetTableBlockData, SheetImageBlockData,
                                 TextBoxBlockData, SheetFieldBlockData], Field(discriminator="type")]


# --- Sheets and the workbook -------------------------------------------------------------------

class SheetData(_Data):
    name: str
    index: int                               # 1 = the first sheet
    state: Literal["visible", "hidden", "very_hidden"]
    used_range: Optional[str] = None         # "A1:F20"; None for an empty sheet
    merged: List[str] = Field(default_factory=list)
    hidden_rows: List[int] = Field(default_factory=list)
    hidden_columns: List[str] = Field(default_factory=list)
    conditional_formats: List[str] = Field(default_factory=list)   # the rules as text; colours are not worked out
    blocks: List[SheetBlockData] = Field(default_factory=list)


class CoverageData(_Data):
    """What the parser captured, and what it could not read: run over many files, it shows gaps."""
    cells: int                               # filled cells in the workbook
    captured: int                            # filled cells that are in a block
    images: int
    unreadable_images: int                   # EMF / WMF
    in_cell_images: int
    embedded_files: int
    charts: int                              # counted, not read
    hidden_sheets: int
    not_understood: List[str] = Field(default_factory=list)   # parts of the file the parser did not read


class SpreadsheetDocumentData(_Data):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    schema_: Literal["kct.spreadsheet-structure/1"] = Field(SPREADSHEET_SCHEMA, alias="schema")
    kind: Literal[EvidenceKind.SPREADSHEET] = EvidenceKind.SPREADSHEET
    file: str
    sha256: str
    size_bytes: int
    title: Optional[str]                     # the workbook's title, or the first heading
    metadata: Dict[str, str]
    sheets: List[SheetData]
    coverage: CoverageData
    attachments: List["AttachmentData"] = Field(default_factory=list)   # completed in structured_document.py
    warnings: List[str] = Field(default_factory=list)

    def to_json(self) -> dict:
        return self.model_dump(mode="json", by_alias=True)

    def blocks(self, type: Optional[str] = None) -> list:
        """Every block of every sheet, sheet by sheet; only one type when given."""
        return [b for sheet in self.sheets for b in sheet.blocks if type is None or b.type == type]

    def sheet(self, name: str) -> Optional[SheetData]:
        return next((sheet for sheet in self.sheets if sheet.name == name), None)


# `attachments` uses AttachmentData of structured_document.py, which in turn may hold a
# spreadsheet document. structured_document.py imports this module and completes both classes.
