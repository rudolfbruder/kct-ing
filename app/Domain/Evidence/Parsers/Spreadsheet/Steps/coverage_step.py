"""CoverageStep: what the parser captured of a workbook, and what it could not read.

Run over many workbooks (at ING, over all evidence), the counts show where the parser falls
short without anyone opening a file: cells not in a block, pictures a model cannot read,
objects the parser does not know.
"""
from __future__ import annotations

from typing import List

from app.Domain.Evidence.Data.spreadsheet_document import CoverageData, SheetData
from app.Domain.Evidence.Parsers.Spreadsheet.sheet_context import Tally
from app.Domain.Evidence.Parsers.Spreadsheet.workbook_package import WorkbookPackage

# Parts of a workbook that the parser knows it does not read; listed so nobody thinks they were read.
KNOWN_UNREAD_PARTS = {
    "xl/vbaProject.bin": "macros (VBA) were not read",
    "xl/externalLinks/": "links to other workbooks were not followed",
    "xl/pivotTables/": "pivot tables were read as their cells only",
    "xl/slicers/": "slicers were not read",
}


class CoverageStep:
    def read(self, package: WorkbookPackage, sheets: List[SheetData], tally: Tally) -> CoverageData:
        for prefix, what in KNOWN_UNREAD_PARTS.items():
            if any(name.startswith(prefix) for name in package.names):
                tally.not_read(what)
        return CoverageData(
            cells=tally.cells,
            captured=tally.captured,
            images=tally.images,
            unreadable_images=tally.unreadable_images,
            in_cell_images=tally.in_cell_images,
            embedded_files=tally.embedded_files,
            charts=tally.charts,
            hidden_sheets=sum(1 for sheet in sheets if sheet.state != "visible"),
            not_understood=tally.not_understood,
        )
