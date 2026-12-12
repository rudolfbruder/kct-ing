"""AnchoredTextRenderer: the evidence as plain text, every unit starting with its address.

    === EV-14.docx: Word document 'Access review KC-0472'
    --- body
    [body.b1] heading 1: Access review KC-0472
    [body.b7] table "SAP P01 users": User | Role | Status
    [body.b7.r1] jdoe | Admin | Disabled
    [body.b9] field (checkbox): Review complete: checked
    comment by M. Kral on [body.b3]: Please also attach the ticket.

    === EV-14.docx › a1: approval_SAMPLE.msg, email 'RE: CHG-881' (Anna Bak, 31.03.2026)
    source: email 'approval_SAMPLE.msg' embedded in EV-14.docx
    [a1 › email.from] Anna Bak <anna.bak@example.com>
    [a1 › body.b1] paragraph: Done, user is locked.
    [a1.a2] plan.vsdx: not parsed: no parser for this kind of file

    === EV-12.xlsx: Excel, 4 sheets (1 hidden) 'Access review KC-0472'
    --- sheet Review
    [Review!A1] heading: Access review KC-0472
    [Review!A3] Control owner: | [Review!C3:F3] J. Novak
    [Review!A11] Result: | [Review!C11] 1 exception {fill #FF0000; comment by M. Kral: See the approval email.}
    [s1.b9] checkbox at Review!B14: Review complete: checked
    [s1.b10] picture at B17: Screenshot (images/s1_2.png)
    --- sheet Export
    [Export!A1:C1] table: Account | Last login | Status
    [Export!A2:C2] user001 | 2026-03-01 | Active
    280 more rows in tables/s3.b1.jsonl, not shown: cite them as Export!A<row>:C<row>

The assessment cites `<evidence file> › <the address in brackets>`, for example
`EV-14.docx › a1 › body.b1`. The text of each unit is the text EvidenceUnits checks a quote
against. Icons of embedded files are left out: they are not evidence. In a workbook every
cell starts with its own address, one line per Excel row; a merged cell shows its whole range.
"""
from __future__ import annotations

from typing import List, Optional

from app.Domain.Evidence.Contracts.evidence_text_renderer import EvidenceTextRenderer
from app.Domain.Evidence.Data.evidence_map import describe
from app.Domain.Evidence.Data.locator import EMAIL_FIELDS, SEPARATOR
from app.Domain.Evidence.Data.spreadsheet_document import SpreadsheetDocumentData
from app.Domain.Evidence.Data.structured_document import AttachmentData, StructuredDocumentData
from app.Domain.Evidence.Services.evidence_units import email_field_text, field_text, row_text
from app.Domain.Evidence.Services.sheet_units import CELL_SEPARATOR, grid_rows, sheet_field_text


class AnchoredTextRenderer(EvidenceTextRenderer):
    def render(self, document: StructuredDocumentData) -> str:
        lines = [f"=== {document.file}: {describe(document)}"]
        lines += self._content(document, prefix="")
        for attachment in document.attachments:
            lines += self._attachment(document.file, attachment)
        return "\n".join(lines)

    def _attachment(self, evidence_file: str, attachment: AttachmentData) -> List[str]:
        if attachment.document is None:
            return ["", f"[{attachment.id}] {attachment.name}: not parsed: {attachment.reason}",
                    f"source: {attachment.source}"]

        lines = ["", f"=== {evidence_file}{SEPARATOR}{attachment.id}: {attachment.name}, {describe(attachment.document)}",
                 f"source: {attachment.source}"]
        lines += self._content(attachment.document, prefix=attachment.id + SEPARATOR)
        for child in attachment.document.attachments:
            lines += self._attachment(evidence_file, child)
        return lines

    def _content(self, document, prefix: str) -> List[str]:
        """The email header, then every part and its blocks, then the comments; a workbook's sheets."""
        if isinstance(document, SpreadsheetDocumentData):
            return self._workbook(document, prefix)
        lines: List[str] = []
        if document.email is not None:
            for field in EMAIL_FIELDS:
                text = email_field_text(document, field)
                if text:
                    lines.append(f"[{prefix}email.{field}] {text}")

        for part in document.parts:
            if not part.blocks:
                continue
            lines.append(f"--- page {part.number}" if part.number else f"--- {part.kind.value}")
            for block in part.blocks:
                lines += self._block(block, prefix)

        for comment in document.comments:
            on = f" on [{prefix}{comment.block}]" if comment.block else ""
            lines.append(f"comment by {comment.author}{on}: {comment.text}")
        return lines

    def _workbook(self, workbook: SpreadsheetDocumentData, prefix: str) -> List[str]:
        lines: List[str] = []
        for sheet in workbook.sheets:
            if not sheet.blocks:
                continue
            hidden = "" if sheet.state == "visible" else f" ({sheet.state.replace('_', ' ')})"
            lines.append(f"--- sheet {sheet.name}{hidden}")
            name = _sheet_address(sheet.name)
            for block in sheet.blocks:
                lines += self._sheet_block(block, name, prefix)
        return lines

    @staticmethod
    def _sheet_block(block, sheet: str, prefix: str) -> List[str]:
        if block.type == "grid":
            # One line per Excel row; every cell with its own address, so each can be cited.
            lines = []
            for row in grid_rows(block):
                cells = [f"[{prefix}{sheet}!{cell.merged or cell.ref}] {cell.text}{_look(cell)}" for cell in row]
                lines.append(CELL_SEPARATOR.join(cells))
            return lines
        if block.type == "heading":
            return [f"[{prefix}{sheet}!{block.ref}] heading: {block.text}"]
        if block.type == "table":
            first, last = block.range.split(":")
            header_end = "".join(char for char in last if char.isalpha()) + str(block.header_row)
            title = f' "{block.name}"' if block.name else ""
            lines = [f"[{prefix}{sheet}!{first}:{header_end}] table{title}: {CELL_SEPARATOR.join(block.columns)}"]
            start = "".join(char for char in first if char.isalpha())
            end = "".join(char for char in last if char.isalpha())
            # A row is cited as its range (Users!A2:D2); one cell as Users!C2.
            lines += [f"[{prefix}{sheet}!{start}{row.row}:{end}{row.row}] {CELL_SEPARATOR.join(row.cells)}"
                      for row in block.rows]
            hidden_rows = block.row_count - len(block.rows)
            if hidden_rows:
                lines.append(f"{hidden_rows} more rows in {block.rows_file}, not shown: "
                             f"cite them as {sheet}!{start}<row>:{end}<row>")
            return lines
        if block.type == "field":
            kind = block.control.value
            return [f"[{prefix}{block.id}] {kind} at {sheet}!{block.ref}: {sheet_field_text(block)}"]
        if block.type == "image":
            if block.icon:
                return []
            unreadable = "" if block.readable else f" ({block.format}: a model cannot read it)"
            return [f"[{prefix}{block.id}] picture at {block.anchor}: {_picture(block.alt_text, block.file)}{unreadable}"]
        return [f"[{prefix}{block.id}] text box at {block.anchor}: {block.text}"]

    @staticmethod
    def _block(block, prefix: str) -> List[str]:
        address = f"[{prefix}{block.id}]"
        if block.type == "table":
            title = f' "{block.title}"' if block.title else ""
            header = row_text(block.rows[0]) if block.rows else ""
            lines = [f"{address} table{title}: {header}"]            # r0, usually the column names
            lines += [f"[{prefix}{row.id}] {row_text(row)}" for row in block.rows[1:]]
            return lines
        if block.type == "field":
            return [f"{address} field ({block.control.value}): {field_text(block)}"]
        if block.type == "image":
            if block.icon:
                return []
            return [f"{address} picture: {_picture(block.alt_text, block.file)}"]
        kind = f"heading {block.level}" if block.type == "heading" else block.type.replace("_", " ")
        return [f"{address} {kind}: {block.text}"]


def _sheet_address(sheet: str) -> str:
    """The sheet name as written in an address: quoted when it has spaces or quotes, as in Excel."""
    if all(char.isalnum() or char in "_." for char in sheet):
        return sheet
    return "'" + sheet.replace("'", "''") + "'"


def _look(cell) -> str:
    """The cell's look and comment, when it has them: ' {bold; fill #FF0000; comment by M. Kral: ...}'."""
    pieces = []
    if cell.bold:
        pieces.append("bold")
    if cell.fill:
        pieces.append(f"fill {cell.fill}")
    if cell.color:
        pieces.append(f"colour {cell.color}")
    if cell.formula:
        pieces.append(f"formula {cell.formula}")
    if cell.link:
        pieces.append(f"link {cell.link}")
    if cell.comment:
        pieces.append(f"comment by {cell.comment.author}: {cell.comment.text}")
    return f" {{{'; '.join(pieces)}}}" if pieces else ""


def _picture(alt_text: Optional[str], file: Optional[str]) -> str:
    """'Screenshot of SU01 (images/body_1.png)'; the image analysis adds what is in it later."""
    pieces = [alt_text] if alt_text else []
    if file:
        pieces.append(f"({file})")
    return " ".join(pieces) or "(not saved)"
