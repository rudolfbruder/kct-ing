"""LocatorData: the address of one unit of evidence, which the assessment cites and code checks.

    <evidence file> › <attachment id> › <unit>

    EV-07.pdf › p3.b5.r3                    row 3 of table p3.b5 of the evidence file itself
    EV-14.docx › a1 › email.from            the sender of the email embedded in the Word file
    EV-14.docx › a1.a1 › p2.b4.r3.c2        a cell of a PDF attached to that email
    EV-12.xlsx › Review!C11                 a cell of a workbook
    EV-12.xlsx › 'Access list'!A3:E3        a range, on a sheet whose name has spaces (quoted as in Excel)

Units:
    <part>.b<n>                  a block; part is p<page>, body, header or footer
    <part>.b<n>.r<n>             a table row (r0 is the first row, usually the column names)
    <part>.b<n>.r<n>.c<n>        a cell (c1 is the first column)
    email.<field>                from, to, cc, bcc, subject, sent_at
    s<n>.b<n>                    a block of a workbook (a picture, a text box)
    <sheet>!<cell>[:<cell>]      a cell or a range of a workbook

"›" is the separator; ">" is accepted too, because it is easier to type.
"""
from __future__ import annotations

import re
from typing import Optional, Tuple

from pydantic import BaseModel, ConfigDict

from app.Domain.Evidence.Exceptions import InvalidLocator

SEPARATOR = " › "
EMAIL_FIELDS = ("from", "to", "cc", "bcc", "subject", "sent_at")

ATTACHMENT = re.compile(r"a\d+(\.a\d+)*")
BLOCK_UNIT = re.compile(r"(?P<part>p\d+|body|header|footer)\.b(?P<block>\d+)"
                        r"(\.r(?P<row>\d+)(\.c(?P<cell>\d+))?)?")
EMAIL_UNIT = re.compile(r"email\.(?P<field>" + "|".join(EMAIL_FIELDS) + ")")
SHEET_BLOCK_UNIT = re.compile(r"s\d+\.b\d+")
# 'Access list'!A3:E3 or Review!C11: a quoted name may hold spaces ('' is one quote, as in Excel).
SHEET_UNIT = re.compile(r"(?:'(?P<quoted>(?:[^']|'')+)'|(?P<plain>[^'!\s]+))!"
                        r"(?P<first>\$?[A-Z]{1,3}\$?\d+)(?::(?P<last>\$?[A-Z]{1,3}\$?\d+))?")


class LocatorData(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    file: str                            # the evidence file's name: "EV-14.docx"
    attachment: Optional[str] = None     # "a1.a1"; None for the evidence file itself
    unit: str                            # "p2.b4.r3.c2", "body.b14", "email.from"

    @classmethod
    def parse(cls, text: str) -> "LocatorData":
        """Read an address written by the assessment. Raises InvalidLocator when it is not one."""
        pieces = [piece.strip() for piece in re.split(r"\s*[›>]\s*", text) if piece.strip()]
        if len(pieces) not in (2, 3):
            raise InvalidLocator(f"Expected '<file> › <unit>' or '<file> › <attachment> › <unit>', got {text!r}")

        file, unit = pieces[0], pieces[-1]
        attachment = pieces[1] if len(pieces) == 3 else None
        if attachment is not None and not ATTACHMENT.fullmatch(attachment):
            raise InvalidLocator(f"{attachment!r} is not an attachment id (a1, a1.a2, ...)")
        if not any(pattern.fullmatch(unit) for pattern in (BLOCK_UNIT, EMAIL_UNIT, SHEET_BLOCK_UNIT, SHEET_UNIT)):
            raise InvalidLocator(f"{unit!r} is not a block, row, cell, email field or sheet cell")
        return cls(file=file, attachment=attachment, unit=unit)

    def __str__(self) -> str:
        return SEPARATOR.join(piece for piece in (self.file, self.attachment, self.unit) if piece)

    # --- The pieces of the unit, for the code that finds it ---

    @property
    def email_field(self) -> Optional[str]:
        match = EMAIL_UNIT.fullmatch(self.unit)
        return match["field"] if match else None

    @property
    def block_id(self) -> Optional[str]:
        """"p3.b5" for "p3.b5.r3.c2"; "s1.b6" for a block of a workbook."""
        if SHEET_BLOCK_UNIT.fullmatch(self.unit):
            return self.unit
        match = BLOCK_UNIT.fullmatch(self.unit)
        return f"{match['part']}.b{match['block']}" if match else None

    @property
    def sheet(self) -> Optional[str]:
        """"Access list" for "'Access list'!A3"; None when the unit is not a sheet cell."""
        match = SHEET_UNIT.fullmatch(self.unit)
        if match is None:
            return None
        return match["plain"] if match["plain"] is not None else match["quoted"].replace("''", "'")

    @property
    def cells(self) -> Optional[Tuple[str, str]]:
        """("A3", "E3") for "Users!A3:E3", ("C11", "C11") for "Review!C11"; $ signs are dropped."""
        match = SHEET_UNIT.fullmatch(self.unit)
        if match is None:
            return None
        first = match["first"].replace("$", "")
        last = (match["last"] or match["first"]).replace("$", "")
        return first, last

    @property
    def row(self) -> Optional[int]:
        match = BLOCK_UNIT.fullmatch(self.unit)
        return int(match["row"]) if match and match["row"] is not None else None

    @property
    def cell(self) -> Optional[int]:
        match = BLOCK_UNIT.fullmatch(self.unit)
        return int(match["cell"]) if match and match["cell"] is not None else None
