"""SpreadsheetEvidenceInputParser: an Excel workbook (.xlsx, .xlsm) as SpreadsheetDocumentData. No AI.

    parsed = SpreadsheetEvidenceInputParser().parse(data, "EV-12.xlsx")
    parsed.document.sheets          every sheet, hidden ones too, with its blocks
    parsed.document.coverage        what was captured, and what could not be read
    parsed.assets                   pictures (images/...) and long tables (tables/<block>.jsonl)
    parsed.found                    files embedded in the sheets

Each sheet is read by the steps, in this order:
    CellStep      every filled cell: shown text, typed value, formula, look, comment, link
    ControlStep   checkboxes and dropdown cells (the dropdown cells leave the grid)
    DrawingStep   pictures, text boxes and charts on the sheet; pictures in cells
    EmbeddedStep  files inserted as objects, and their icons
    RegionStep    the remaining cells as headings, grids and tables
The blocks are then sorted into reading order (top row first, then left column) and numbered.

openpyxl reads the cells and styles. It gets a copy of the file without the drawings, because
it opens every picture while loading and one broken picture would stop it (see WorkbookPackage).
"""
from __future__ import annotations

import hashlib
import io
import json
import zipfile
from pathlib import Path
from typing import Dict, List

import olefile
import openpyxl
from openpyxl.utils.exceptions import InvalidFileException

from app.Domain.Evidence.Contracts.evidence_input_parser import EvidenceInputParser
from app.Domain.Evidence.Data.spreadsheet_document import SheetData, SpreadsheetDocumentData
from app.Domain.Evidence.Data.structured_document import FoundAttachmentData, ParsedEvidenceData
from app.Domain.Evidence.Enums import EvidenceKind
from app.Domain.Evidence.Exceptions import InvalidEvidenceError
from app.Domain.Evidence.Parsers.Spreadsheet.cell_text import CellText
from app.Domain.Evidence.Parsers.Spreadsheet.sheet_context import SheetContext, Tally, cell_ref
from app.Domain.Evidence.Parsers.Spreadsheet.Steps.cell_step import CellStep
from app.Domain.Evidence.Parsers.Spreadsheet.Steps.control_step import ControlStep
from app.Domain.Evidence.Parsers.Spreadsheet.Steps.coverage_step import CoverageStep
from app.Domain.Evidence.Parsers.Spreadsheet.Steps.drawing_step import DrawingStep
from app.Domain.Evidence.Parsers.Spreadsheet.Steps.embedded_step import EmbeddedStep
from app.Domain.Evidence.Parsers.Spreadsheet.Steps.region_step import RegionStep
from app.Domain.Evidence.Parsers.Spreadsheet.workbook_package import WorkbookPackage
from app.Domain.Evidence.Services.ole_unwrapper import OleUnwrapper
from app.Domain.Evidence.Services.picture_blocks import PictureBlocks



class SpreadsheetEvidenceInputParser(EvidenceInputParser):
    kind = EvidenceKind.SPREADSHEET
    extensions = (".xlsx", ".xlsm")

    def __init__(self, pictures: PictureBlocks = None, unwrapper: OleUnwrapper = None) -> None:
        self.pictures = pictures or PictureBlocks()
        self.cells = CellStep(CellText())
        self.controls = ControlStep()
        self.drawings = DrawingStep()
        self.embedded = EmbeddedStep(unwrapper or OleUnwrapper())
        self.regions = RegionStep()
        self.coverage = CoverageStep()

    def parse(self, data: bytes, file_name: str, folder: str = "") -> ParsedEvidenceData:
        name = Path(file_name).name
        package, values, formulas = self._open(data, name)

        assets: Dict[str, bytes] = {}
        found: List[FoundAttachmentData] = []
        warnings: List[str] = []
        tally = Tally()
        sheets = []
        for index, (sheet_name, part) in enumerate(package.sheet_parts().items(), start=1):
            if sheet_name not in values.sheetnames:
                continue
            context = SheetContext(package=package, part=part, name=sheet_name, index=index, folder=folder,
                                   values=values[sheet_name], formulas=formulas[sheet_name], assets=assets,
                                   found=found, warnings=warnings, tally=tally, pictures=self.pictures)
            sheets.append(self._sheet(context))

        if package.has("xl/vbaProject.bin"):
            warnings.append("The workbook has macros; they were not read")
        document = SpreadsheetDocumentData(
            file=name,
            sha256=hashlib.sha256(data).hexdigest(),
            size_bytes=len(data),
            title=values.properties.title or _first_heading(sheets),
            metadata=_metadata(values.properties),
            sheets=sheets,
            coverage=self.coverage.read(package, sheets, tally),
            warnings=warnings,
        )
        return ParsedEvidenceData(document=document, assets=assets, found=found)

    @staticmethod
    def _open(data: bytes, name: str):
        """The package, and the workbook twice: with saved values, and with formulas."""
        if _is_encrypted(data):
            raise InvalidEvidenceError(f"{name}: the workbook is protected with a password")
        try:
            package = WorkbookPackage(data)
            readable = package.for_openpyxl()
            # keep_links=False: links to other workbooks are not loaded (the coverage lists them).
            values = openpyxl.load_workbook(io.BytesIO(readable), data_only=True, keep_links=False)
            formulas = openpyxl.load_workbook(io.BytesIO(readable), data_only=False, keep_links=False)
        except (zipfile.BadZipFile, KeyError, InvalidFileException, ValueError, TypeError, OSError) as exc:
            raise InvalidEvidenceError(f"{name}: not a readable Excel workbook ({exc})") from exc
        return package, values, formulas

    def _sheet(self, context: SheetContext) -> SheetData:
        self.cells.read(context)
        self.controls.read(context)
        self.drawings.read(context)
        self.embedded.read(context)
        self.regions.read(context)

        sheet = context.values
        blocks = self._numbered(context)
        return SheetData(
            name=context.name,
            index=context.index,
            state=sheet.sheet_state,
            used_range=_used_range(context),
            merged=[str(merged) for merged in sheet.merged_cells.ranges],
            hidden_rows=sorted(row for row, dimension in sheet.row_dimensions.items() if dimension.hidden),
            hidden_columns=sorted(letter for letter, dimension in sheet.column_dimensions.items() if dimension.hidden),
            conditional_formats=_conditional_formats(sheet),
            blocks=blocks,
        )

    @staticmethod
    def _numbered(context: SheetContext) -> list:
        """The blocks in reading order with their ids; long tables get their rows file."""
        ordered = sorted(context.placed, key=lambda placed: placed[0])
        blocks = []
        for number, (_, block) in enumerate(ordered, start=1):
            block_id = f"s{context.index}.b{number}"
            update = {"id": block_id}
            rows = context.full_rows.get(id(block))
            if rows is not None:
                rows_file = f"tables/{block_id}.jsonl"
                lines = [json.dumps(row.model_dump(), ensure_ascii=False) for row in rows]
                context.assets[f"{context.folder}{rows_file}"] = ("\n".join(lines) + "\n").encode("utf-8")
                update["rows_file"] = f"{context.folder}{rows_file}"
            blocks.append(block.model_copy(update=update))
        return blocks


def _is_encrypted(data: bytes) -> bool:
    """A workbook with a password is not a ZIP but an OLE file with an EncryptedPackage stream."""
    if not data.startswith(b"\xd0\xcf\x11\xe0"):
        return False
    try:
        with olefile.OleFileIO(io.BytesIO(data)) as ole:
            return ole.exists("EncryptedPackage")
    except OSError:
        return False


def _used_range(context: SheetContext):
    """The smallest range around the filled cells, merged cells included at their full size."""
    if not context.all_cells:
        return None
    rows = [row for row, _ in context.all_cells]
    columns = [column for _, column in context.all_cells]
    for merged in context.values.merged_cells.ranges:
        rows += [merged.min_row, merged.max_row]
        columns += [merged.min_col, merged.max_col]
    return f"{cell_ref(min(rows), min(columns))}:{cell_ref(max(rows), max(columns))}"


def _conditional_formats(sheet) -> List[str]:
    """Each rule as text: "C2:C29: cellIs equal \\"Disabled\\"". The colours they give are not worked out."""
    rules = []
    for formatting in sheet.conditional_formatting:
        for rule in formatting.rules:
            condition = " ".join(str(part) for part in (rule.type, rule.operator, *(rule.formula or [])) if part)
            rules.append(f"{formatting.sqref}: {condition}")
    return rules


def _first_heading(sheets: List[SheetData]):
    for sheet in sheets:
        if sheet.state != "visible":
            continue
        for block in sheet.blocks:
            if block.type == "heading":
                return block.text
    return None


def _metadata(properties) -> Dict[str, str]:
    values = {"title": properties.title, "author": properties.creator, "subject": properties.subject,
              "last_modified_by": properties.lastModifiedBy,
              "created": properties.created.isoformat() if properties.created else None,
              "modified": properties.modified.isoformat() if properties.modified else None}
    return {key: str(value) for key, value in values.items() if value}
