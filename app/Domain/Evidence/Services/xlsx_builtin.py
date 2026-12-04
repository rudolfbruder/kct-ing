"""Excel (.xlsx, .xlsm) to PDF with nothing but Python itself.

    to_pdf(Path("EV-03.xlsx"), Path("EV-03.pdf"))

Every sheet becomes a heading and a table with Excel's column letters and row numbers, so a
reader (or the AI) can point at "Sheet1!C12". Wide sheets are cut into tables of at most
COLUMNS columns; very long sheets stop after MAX_ROWS rows, with a note.
Values are shown as Excel stores them: text, numbers, TRUE/FALSE, dates (when the cell has a
date format), and the result of formulas (as last calculated by Excel). Hidden sheets are
marked "(hidden)". Pictures and charts in the workbook are not shown.
"""
from __future__ import annotations

import re
import zipfile
from datetime import datetime, timedelta
from pathlib import Path, PurePosixPath
from typing import Dict, List, Optional
from xml.etree import ElementTree

from app.Domain.Evidence.Services.docx_builtin import Para, Run, TableBlock, render
from app.Domain.Evidence.Exceptions import ConversionError

S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"

COLUMNS = 8          # columns per table on an A4 page
MAX_ROWS = 3000      # rows per sheet
DATE_FORMATS = set(range(14, 23)) | set(range(45, 48))


def column_letter(index: int) -> str:
    """0 -> A, 25 -> Z, 26 -> AA"""
    letters = ""
    index += 1
    while index:
        index, rest = divmod(index - 1, 26)
        letters = chr(65 + rest) + letters
    return letters


def _column_index(ref: str) -> int:
    letters = re.match(r"[A-Z]+", ref).group(0)
    number = 0
    for letter in letters:
        number = number * 26 + ord(letter) - 64
    return number - 1


class _Workbook:
    def __init__(self, package: zipfile.ZipFile) -> None:
        self.package = package
        names = set(package.namelist())
        if "xl/workbook.xml" not in names:
            raise ConversionError("not an Excel workbook (xl/workbook.xml is missing)")
        self.strings = self._strings(names)
        self.date_styles = self._date_styles(names)
        self.date1904 = False

    def _xml(self, name: str):
        return ElementTree.fromstring(self.package.read(name))

    def _strings(self, names: set) -> List[str]:
        if "xl/sharedStrings.xml" not in names:
            return []
        out = []
        for si in self._xml("xl/sharedStrings.xml").findall(f"{S}si"):
            parts = si.findall(f"{S}t") + si.findall(f"{S}r/{S}t")   # not the phonetic (rPh) text
            out.append("".join(t.text or "" for t in parts))
        return out

    def _date_styles(self, names: set) -> set:
        """Indexes of cell styles that show a date."""
        if "xl/styles.xml" not in names:
            return set()
        root = self._xml("xl/styles.xml")
        custom = {}
        formats = root.find(f"{S}numFmts")
        for fmt in (formats if formats is not None else []):
            code = re.sub(r'"[^"]*"|\[[^\]]*\]', "", fmt.get("formatCode", "").lower())
            custom[int(fmt.get("numFmtId"))] = bool(re.search(r"[dym]", code)) and not re.search(r"[0#?]", code)
        found = set()
        xfs = root.find(f"{S}cellXfs")
        for index, xf in enumerate(xfs if xfs is not None else []):
            fid = int(xf.get("numFmtId", "0"))
            if fid in DATE_FORMATS or custom.get(fid):
                found.add(index)
        return found

    def sheets(self):
        """(name, hidden, part) of every sheet, in workbook order."""
        root = self._xml("xl/workbook.xml")
        props = root.find(f"{S}workbookPr")
        self.date1904 = props is not None and props.get("date1904") in ("1", "true")
        rels = {}
        rel_name = "xl/_rels/workbook.xml.rels"
        if rel_name in self.package.namelist():
            for rel in self._xml(rel_name).findall(f"{REL}Relationship"):
                target = rel.get("Target", "")
                rels[rel.get("Id")] = target.lstrip("/") if target.startswith("/") else "xl/" + target
        for sheet in root.iter(f"{S}sheet"):
            part = rels.get(sheet.get(f"{R}id"))
            if part:
                yield sheet.get("name", "Sheet"), sheet.get("state", "visible") != "visible", part

    def rows(self, part: str):
        """{row number: {column index: text}} of one sheet, and whether it was cut off."""
        rows: Dict[int, Dict[int, str]] = {}
        cut = False
        for row in self._xml(part).iter(f"{S}row"):
            number = int(row.get("r", len(rows) + 1))
            if len(rows) >= MAX_ROWS:
                cut = True
                break
            cells = {}
            for position, cell in enumerate(row.findall(f"{S}c")):
                ref = cell.get("r")
                column = _column_index(ref) if ref else position
                text = self._value(cell)
                if text != "":
                    cells[column] = text
            if cells:
                rows[number] = cells
        return rows, cut

    def _value(self, cell) -> str:
        kind = cell.get("t", "n")
        value = cell.find(f"{S}v")
        raw = value.text if value is not None and value.text is not None else ""
        if kind == "s":
            try:
                return self.strings[int(raw)]
            except (ValueError, IndexError):
                return raw
        if kind == "inlineStr":
            return "".join(t.text or "" for t in cell.iter(f"{S}t"))
        if kind == "b":
            return "TRUE" if raw == "1" else "FALSE"
        if kind in ("str", "e"):
            return raw
        if raw and int(cell.get("s", "0")) in self.date_styles:
            try:
                return self._date(float(raw))
            except (ValueError, OverflowError):
                return raw
        if raw.endswith(".0"):
            raw = raw[:-2]
        return raw

    def _date(self, serial: float) -> str:
        start = datetime(1904, 1, 1) if self.date1904 else datetime(1899, 12, 30)
        moment = start + timedelta(days=serial)
        return moment.strftime("%Y-%m-%d") if serial == int(serial) else moment.strftime("%Y-%m-%d %H:%M")


def blocks(source: Path) -> list:
    """The workbook as paragraphs and tables (see docx_builtin.render)."""
    try:
        package = zipfile.ZipFile(source)
    except zipfile.BadZipFile as exc:
        raise ConversionError(f"{Path(source).name} is not a valid .xlsx (not a ZIP file)") from exc
    out: list = [Para([Run(PurePosixPath(Path(source).name).stem)], style="title")]
    with package:
        book = _Workbook(package)
        for name, hidden, part in book.sheets():
            out.append(Para([Run(f"Sheet: {name}" + (" (hidden)" if hidden else ""))], style="h1"))
            try:
                rows, cut = book.rows(part)
            except (KeyError, ElementTree.ParseError) as exc:
                out.append(Para([Run(f"(sheet not readable: {exc})", italic=True)]))
                continue
            if not rows:
                out.append(Para([Run("(empty sheet)", italic=True)]))
                continue
            used = sorted({c for cells in rows.values() for c in cells})
            for start in range(0, len(used), COLUMNS):
                columns = used[start:start + COLUMNS]
                if len(used) > COLUMNS:
                    out.append(Para([Run(f"Columns {column_letter(columns[0])} to {column_letter(columns[-1])}",
                                         bold=True)]))
                table = [[""] + [column_letter(c) for c in columns]]
                table += [[str(number)] + [cells.get(c, "") for c in columns]
                          for number, cells in rows.items() if any(c in cells for c in columns)]
                out.append(TableBlock(table, widths=[0.45] + [1.0] * len(columns)))
            if cut:
                out.append(Para([Run(f"(only the first {MAX_ROWS} rows are shown)", italic=True)]))
    return out


def to_pdf(source: Path, pdf: Path) -> Path:
    """Convert one .xlsx / .xlsm into pdf, with the standard library only."""
    try:
        return render(blocks(source), pdf, Path(source).stem)
    except ElementTree.ParseError as exc:
        raise ConversionError(f"{Path(source).name}: the Excel XML cannot be read ({exc})") from exc
