"""EvidenceUnits: finds the unit a locator points at, and the text that belongs to it.

    units = EvidenceUnits()
    found = units.find(document, LocatorData.parse("EV-14.docx › a1.a1 › p2.b4.r3"))
    found.text          "jdoe | Admin | Disabled | 31.03.2026"
    found.bbox          the row's box on page 2 (PDF only)

The text of a unit is the same text the AnchoredTextRenderer shows the assessment, so a quote
copied from that text is found again here. Table cells are joined with " | ". Units of a
workbook (Review!C11, s1.b6) are found by SheetUnits.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

from app.Domain.Evidence.Data.locator import LocatorData
from app.Domain.Evidence.Data.spreadsheet_document import SpreadsheetDocumentData
from app.Domain.Evidence.Data.structured_document import (AttachmentData, BlockData, PersonData,
                                                          StructuredDocumentData, TableRowData)

from app.Domain.Evidence.Services.sheet_units import RowsReader, SheetUnits

CELL_SEPARATOR = " | "


@dataclass
class FoundUnit:
    document: object                           # the document the unit is in (an attachment's document when nested)
    attachment: Optional[AttachmentData]       # that attachment; None for the evidence file itself
    text: str
    part: Optional[str] = None                 # "p3"; a workbook: the sheet name; None for email header fields
    block: Optional[BlockData] = None
    bbox: Optional[List[float]] = None
    cell: Optional[str] = None                 # a workbook: "Review!C11", as cited


class EvidenceUnits:
    def __init__(self, sheets: SheetUnits = None) -> None:
        self.sheets = sheets or SheetUnits()

    def find(self, document, locator: LocatorData, rows: Optional[RowsReader] = None) -> Tuple[Optional[FoundUnit], str]:
        """The unit, or None and the reason why it does not exist. `rows` reads a workbook's long
        tables from the files next to the JSON (only needed for rows after the first 20)."""
        if locator.file != document.file:
            return None, f"the evidence file is {document.file!r}, not {locator.file!r}"

        attachment = None
        if locator.attachment:
            attachment = self.attachment(document, locator.attachment)
            if attachment is None:
                return None, f"{document.file} has no attachment {locator.attachment}"
            if attachment.document is None:
                return None, f"attachment {locator.attachment} ({attachment.name}) was not parsed: {attachment.reason}"
            document = attachment.document

        if isinstance(document, SpreadsheetDocumentData):
            return self._sheet_unit(document, attachment, locator, rows)
        if locator.sheet is not None:
            return None, f"{document.file} is not a workbook, so it has no sheet cells"
        if locator.email_field:
            return self._email_field(document, attachment, locator.email_field)
        return self._block_unit(document, attachment, locator)

    def _sheet_unit(self, workbook, attachment, locator: LocatorData, rows) -> Tuple[Optional[FoundUnit], str]:
        found, reason = self.sheets.find(workbook, locator, rows)
        if found is None:
            return None, reason
        text, block, sheet = found
        cell = locator.unit if locator.sheet is not None else None
        return FoundUnit(document=workbook, attachment=attachment, text=text, part=sheet, block=block, cell=cell), ""

    @staticmethod
    def attachment(document, attachment_id: str) -> Optional[AttachmentData]:
        """Walk down "a1.a2": attachment a1 of the document, then a1.a2 of that one."""
        pieces = attachment_id.split(".")
        found = None
        for depth in range(1, len(pieces) + 1):
            wanted = ".".join(pieces[:depth])
            found = next((a for a in document.attachments if a.id == wanted), None)
            if found is None:
                return None
            if depth < len(pieces):
                if found.document is None:
                    return None
                document = found.document
        return found

    @staticmethod
    def _email_field(document, attachment, field: str) -> Tuple[Optional[FoundUnit], str]:
        if getattr(document, "email", None) is None:
            return None, f"{document.file} is not an email"
        text = email_field_text(document, field)
        if text is None:
            return None, f"the email has no {field}"
        return FoundUnit(document=document, attachment=attachment, text=text), ""

    @staticmethod
    def _block_unit(document, attachment, locator: LocatorData) -> Tuple[Optional[FoundUnit], str]:
        part_id = locator.block_id.split(".")[0]
        part = next((p for p in document.parts if p.id == part_id), None)
        if part is None:
            return None, f"{document.file} has no part {part_id}"
        block = next((b for b in part.blocks if b.id == locator.block_id), None)
        if block is None:
            return None, f"{document.file} has no block {locator.block_id}"

        if locator.row is None:
            return FoundUnit(document, attachment, block_text(block), part.id, block, block.bbox), ""

        if block.type != "table":
            return None, f"{locator.block_id} is a {block.type}, not a table"
        if locator.row >= len(block.rows):
            return None, f"table {locator.block_id} has rows r0 to r{len(block.rows) - 1}"
        row = block.rows[locator.row]
        bbox = row.bbox or block.bbox

        if locator.cell is None:
            return FoundUnit(document, attachment, row_text(row), part.id, block, bbox), ""
        if not 1 <= locator.cell <= len(row.cells):
            return None, f"row {row.id} has cells c1 to c{len(row.cells)}"
        return FoundUnit(document, attachment, row.cells[locator.cell - 1], part.id, block, bbox), ""


# --- The text of each kind of unit (shared with the AnchoredTextRenderer) -----------------------

def row_text(row: TableRowData) -> str:
    return CELL_SEPARATOR.join(row.cells)


def field_text(block) -> str:
    """'Review complete: checked', 'Result: Effective'."""
    if block.checked is not None:
        return f"{block.label}: {'checked' if block.checked else 'not checked'}"
    return f"{block.label}: {block.value or ''}".rstrip()


def block_text(block: BlockData) -> str:
    if block.type == "table":
        lines = [block.title] if block.title else []
        return "\n".join(lines + [row_text(row) for row in block.rows])
    if block.type == "field":
        return field_text(block)
    if block.type == "image":
        return block.alt_text or ""
    return block.text


def person_text(person: PersonData) -> str:
    if person.name and person.address:
        return f"{person.name} <{person.address}>"
    return person.name or person.address


def email_field_text(document: StructuredDocumentData, field: str) -> Optional[str]:
    """The text of an email header field, None when the email does not have it."""
    email = document.email
    if field == "from":
        return person_text(email.sender) if email.sender else None
    if field in ("to", "cc", "bcc"):
        people = getattr(email, field)
        return "; ".join(person_text(p) for p in people) if people else None
    return getattr(email, field) or None              # subject, sent_at
