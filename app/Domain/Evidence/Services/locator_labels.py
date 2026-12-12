"""LocatorLabels: says where a unit is in words a tester understands, without ids.

    labels.label(document, "p3.b5.r4.c3")   'page 3, table "2. Access list", row 4, column "Status"'
    labels.label(document, "body.b14")      'section "2. Steps › 2.1 Access", paragraph 14'
    labels.label(document, "email.from")    'email header "From"'
    labels.label(workbook, "Review!C11")    'sheet "Review", cell C11 (row "Result:")'

Made by code from the parsed document, never by AI.
"""
from __future__ import annotations

from typing import List, Optional

from app.Domain.Evidence.Data.locator import LocatorData
from app.Domain.Evidence.Data.spreadsheet_document import SpreadsheetDocumentData
from app.Domain.Evidence.Data.structured_document import PartData, StructuredDocumentData
from app.Domain.Evidence.Enums import PartKind
from app.Domain.Evidence.Services.sheet_units import SheetUnits

EMAIL_FIELD_NAMES = {"from": "From", "to": "To", "cc": "Cc", "bcc": "Bcc", "subject": "Subject", "sent_at": "Sent"}
BLOCK_KIND_NAMES = {"heading": "heading", "paragraph": "paragraph", "list_item": "list item",
                    "image": "picture", "field": "field"}
FRONT_MATTER = "front_matter"           # the blocks before the first heading: no section to name


class LocatorLabels:
    def __init__(self, sheets: SheetUnits = None) -> None:
        self.sheets = sheets or SheetUnits()

    def label(self, document, unit: str) -> str:
        """`unit` is the last piece of an address: "p3.b5.r4.c3", "body.b14", "email.from", "Review!C11"."""
        locator = LocatorData(file=document.file, unit=unit)
        if isinstance(document, SpreadsheetDocumentData):
            return self.sheets.label(document, locator)
        if locator.email_field:
            return f'email header "{EMAIL_FIELD_NAMES[locator.email_field]}"'

        part = next(p for p in document.parts if p.id == locator.block_id.split(".")[0])
        block = next(b for b in part.blocks if b.id == locator.block_id)
        pieces = [self._place(document, part, block.id)]

        if block.type != "table":
            number = block.id.rsplit(".b", 1)[1]
            name = f' "{block.label}"' if block.type == "field" else f" {number}"
            pieces.append(BLOCK_KIND_NAMES[block.type] + name)
            return ", ".join(pieces)

        pieces.append(f'table "{self._table_name(document, part, block)}"')
        if locator.row is not None:
            pieces.append("header row" if locator.row == 0 else f"row {locator.row}")
        if locator.cell is not None:
            pieces.append(self._column(block, locator.cell))
        return ", ".join(pieces)

    def _place(self, document: StructuredDocumentData, part: PartData, block_id: str) -> str:
        """'page 3' for PDF pages; the section path for Word and email bodies; 'header' or 'footer'."""
        if part.kind == PartKind.PAGE:
            return f"page {part.number}"
        if part.kind != PartKind.BODY:
            return part.kind.value
        path = self._section_path(document, block_id)
        return f'section "{" › ".join(path)}"' if path else "body"

    @staticmethod
    def _section_path(document: StructuredDocumentData, block_id: str) -> List[str]:
        """Titles from the top section down to the one holding the block: ["2. Steps", "2.1 Access"]."""
        if document.sections_from != "headings":
            return []
        open_sections: List = []                      # the sections around the current one, top first
        for key, section in document.sections.items():
            while open_sections and open_sections[-1].level >= section.level:
                open_sections.pop()
            open_sections.append(section)
            if block_id in section.blocks:
                return [] if key == FRONT_MATTER else [s.title for s in open_sections]
        return []

    def _table_name(self, document: StructuredDocumentData, part: PartData, table) -> str:
        """Its own title; on a PDF page the heading of its section; else its first column names."""
        if table.title:
            return table.title
        if part.kind == PartKind.PAGE:
            heading = self._section_title(document, table.id)
            if heading:
                return heading
        first_row = table.rows[0].cells if table.rows else []
        return ", ".join(cell for cell in first_row[:3] if cell) or table.id

    @staticmethod
    def _section_title(document: StructuredDocumentData, block_id: str) -> Optional[str]:
        for key, section in document.sections.items():
            if block_id in section.blocks and key != FRONT_MATTER:
                return section.title
        return None

    @staticmethod
    def _column(table, cell: int) -> str:
        names = table.rows[0].cells if table.rows else []
        if cell <= len(names) and names[cell - 1]:
            return f'column "{names[cell - 1]}"'
        return f"column {cell}"
