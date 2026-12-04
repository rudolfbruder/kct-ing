"""StructuredPdfFactory: a fake evidence PDF with every structure the evidence parser must read.

    StructuredPdfFactory().create(folder)          writes EV-07_user_access_review_SAMPLE.pdf
    StructuredPdfFactory(bookmarks=False).make()   the PDF as bytes, without bookmarks

What is inside (pure Python, app/Support/Pdf/simple_pdf.py, so it also runs on the ING
machine):
    page 1   running header, logo and "Page N of 4" footer on every page (repeated lines),
             a title, numbered headings, paragraphs, and a ruled table (borders drawn) with
             a cell whose text wraps over two lines
    page 2   the ruled table continues, with its header row repeated; then a system export
             as a table WITHOUT borders (columns by spacing only) whose comment column wraps
    page 3   a sign-off form (label and value pairs) that is also a fillable PDF form (fields
             with values and a ticked check box), a bulleted list with a wrapped item, a
             numbered list, a web link to a ticket, and a screenshot
    page 4   a scanned page: only a picture, no text
    files    an approval PDF and a text note embedded in the PDF (paperclip list)
With bookmarks=True (default) the PDF has a bookmark per heading; without, the parser must
find the headings by their size and boldness.

The values below are used by tests (tests/Unit/Domain/Evidence/Parsers/Pdf/): change both together.
"""
from __future__ import annotations

from pathlib import Path
from typing import List, Union

from factories.images import plain_png
from factories.pdf_factory import save_bytes
from app.Support.Pdf.simple_pdf import SimplePdf, text_width

PAGES = 4
LEFT = 56

GRID_HEADER = ["User", "Role", "Approved by", "Comment"]
GRID_ROWS = [
    ["jdoe", "Admin", "M. Smith", "Access removed after leaver ticket SD-104471 was closed"],
    ["akim", "Read only", "M. Smith", "Confirmed"],
    ["bvos", "Operator", "L. de Wit", "Confirmed"],
    ["cnaa", "Admin", "L. de Wit", "Role reduced to Operator"],
    ["dpet", "Read only", "M. Smith", "Confirmed"],
    ["evan", "Operator", "M. Smith", "Confirmed"],
    ["fmul", "Admin", "L. de Wit", "Exception EXC-2026-031 approved by CISO"],
    ["gbak", "Read only", "M. Smith", "Confirmed"],
]
GRID_ROWS_PAGE_1 = 5          # the rest goes to page 2, under a repeated header

EXPORT_HEADER = ["Account", "Last login", "Status", "Comment"]
EXPORT_ROWS = [
    ["svc_backup", "2026-09-28", "Active", "Service account, owner IAM Operations"],
    ["jdoe", "2026-07-02", "Disabled", "Disabled on 2026-07-03 after leaver process"],
    ["akim", "2026-09-30", "Active", "-"],
    ["tmp_audit", "2026-08-14", "Locked", "Temporary account for audit, locked after use"],
]
EXPORT_COLUMNS = [LEFT, 156, 246, 316]

SIGN_OFF = [("Control", "KC-0472 Quarterly user access review"), ("Reviewer", "M. Smith"),
            ("Review date", "2026-10-03"), ("Result", "Effective, 2 findings resolved")]
# form fields over the sign-off values: (field name, label in SIGN_OFF)
FORM_FIELDS = [("reviewer", "Reviewer"), ("review_date", "Review date")]
APPROVED_BOX = "approved"           # a ticked check box next to the result

CHECKS = ["Every manager confirmed the accounts of their team in the workflow tool.",
          "Leavers were checked against the HR leaver list of Q3 2026; one account (jdoe) was still active "
          "and its access was removed.",
          "Exceptions were approved by the CISO office."]
ACTIONS = ["Remove the access of jdoe.", "Reduce the role of cnaa to Operator."]
TICKET = "SD-104471"
TICKET_URL = "https://servicedesk.example.com/ticket/SD-104471"


def _wrap(text: str, width: float, size: float, font: str = "regular") -> List[str]:
    lines, current = [], ""
    for word in text.split():
        trial = f"{current} {word}".strip()
        if current and text_width(trial, font, size) > width:
            lines.append(current)
            current = word
        else:
            current = trial
    return lines + ([current] if current else [])


class StructuredPdfFactory:
    name = "EV-07_user_access_review_SAMPLE.pdf"

    def __init__(self, bookmarks: bool = True, attachments: bool = True) -> None:
        self.bookmarks = bookmarks
        self.attachments = attachments

    # --- building blocks --------------------------------------------------------------------

    def _furniture(self, pdf: SimplePdf, page: int, logo) -> None:
        height = pdf.height
        pdf.text(LEFT, height - 30, "ACME Bank - Identity and Access Management (SAMPLE)", size=8, gray=0.4)
        if logo is not None:
            pdf.image(logo, pdf.width - LEFT - 40, height - 40, 40, 20)
        pdf.text(LEFT, 30, f"Page {page} of {PAGES}", size=8, gray=0.4)

    def _heading(self, pdf: SimplePdf, y: float, title: str, size: float = 13, level: int = 1) -> float:
        pdf.text(LEFT, y, title, font="bold", size=size)
        if self.bookmarks:
            pdf.bookmark(title, y + size, level)
        return y - size - 10

    @staticmethod
    def _paragraph(pdf: SimplePdf, y: float, text: str, size: float = 10) -> float:
        for line in _wrap(text, pdf.width - 2 * LEFT, size):
            pdf.text(LEFT, y, line, size=size)
            y -= size * 1.35
        return y - 8

    @staticmethod
    def _grid(pdf: SimplePdf, y: float, rows: List[List[str]]) -> float:
        """A table with drawn borders; long cells wrap inside the cell."""
        columns = [LEFT, 126, 206, 286, pdf.width - LEFT]
        size, pad = 9, 4
        start = y
        for row_index, row in enumerate(rows):
            cells = [_wrap(text, columns[i + 1] - columns[i] - 2 * pad, size,
                           "bold" if row_index == 0 else "regular") for i, text in enumerate(row)]
            height = max(len(c) for c in cells) * (size + 3) + 2 * pad
            pdf.line(columns[0], y, columns[-1], y, gray=0.3)
            for i, lines in enumerate(cells):
                for n, line in enumerate(lines):
                    pdf.text(columns[i] + pad, y - pad - size - n * (size + 3), line, size=size,
                             font="bold" if row_index == 0 else "regular")
            y -= height
        pdf.line(columns[0], y, columns[-1], y, gray=0.3)
        for x in columns:
            pdf.line(x, start, x, y, gray=0.3)
        return y - 18

    @staticmethod
    def _export(pdf: SimplePdf, y: float) -> float:
        """A system export: columns by spacing only, no borders; the comment wraps."""
        size, step = 9, 12
        for row_index, row in enumerate([EXPORT_HEADER] + EXPORT_ROWS):
            font = "bold" if row_index == 0 else "regular"
            comment = _wrap(row[3], pdf.width - LEFT - EXPORT_COLUMNS[3], size, font)
            for i in range(3):
                pdf.text(EXPORT_COLUMNS[i], y, row[i], size=size, font=font)
            for n, line in enumerate(comment):
                pdf.text(EXPORT_COLUMNS[3], y - n * step, line, size=size, font=font)
            y -= step * len(comment)
        return y - 14

    @staticmethod
    def _list(pdf: SimplePdf, y: float, markers: List[str], items: List[str], size: float = 10) -> float:
        """A list: the marker indented a little, the text (and its wrapped lines) further right."""
        text_x = LEFT + 20
        for marker, item in zip(markers, items):
            pdf.text(LEFT + 6, y, marker, size=size)
            for line in _wrap(item, pdf.width - LEFT - text_x, size):
                pdf.text(text_x, y, line, size=size)
                y -= size * 1.35
        return y - 8

    # --- the document -----------------------------------------------------------------------

    def make(self) -> bytes:
        pdf = SimplePdf(title="User access review Q3 2026 (SAMPLE)")
        logo = pdf.add_image(plain_png(80, 40, (255, 98, 0), 1))
        screenshot = pdf.add_image(plain_png(480, 220, (0, 0, 102), 8))
        scan = pdf.add_image(plain_png(420, 594, (200, 200, 200), 30))
        top = pdf.height - 72

        pdf.new_page()
        self._furniture(pdf, 1, logo)
        pdf.text(LEFT, top, "User Access Review Q3 2026", font="bold", size=18)
        if self.bookmarks:
            pdf.bookmark("User Access Review Q3 2026", top + 18, 1)
        y = self._paragraph(pdf, top - 28, "This document is the evidence of the quarterly user access review of "
                            "the payments application (SAMPLE data). Every account with access was reviewed by its "
                            "manager; the results are in the tables below.")
        y = self._heading(pdf, y, "1. Scope", level=2)
        y = self._paragraph(pdf, y, "All 8 accounts with the roles Admin, Operator or Read only on 30 September 2026.")
        y = self._heading(pdf, y, "2. Access list", level=2)
        self._grid(pdf, y, [GRID_HEADER] + GRID_ROWS[:GRID_ROWS_PAGE_1])

        pdf.new_page()
        self._furniture(pdf, 2, logo)
        y = self._grid(pdf, top, [GRID_HEADER] + GRID_ROWS[GRID_ROWS_PAGE_1:])
        y = self._heading(pdf, y, "3. System export", level=2)
        y = self._paragraph(pdf, y, "Accounts as exported from the identity system on 2026-10-01:")
        self._export(pdf, y)

        pdf.new_page()
        self._furniture(pdf, 3, logo)
        y = self._heading(pdf, top, "4. Sign-off", level=2)
        fields = {label: name for name, label in FORM_FIELDS}
        for label, value in SIGN_OFF:
            pdf.text(LEFT, y, label, font="bold", size=10)
            pdf.text(LEFT + 120, y, value, size=10)
            if label in fields:
                pdf.text_field(fields[label], LEFT + 118, y - 3, 200, 14, value)
            if label == "Result":
                pdf.checkbox(APPROVED_BOX, LEFT + 330, y - 1, 10, checked=True)
            y -= 16
        y -= 10
        y = self._paragraph(pdf, y, "Checks done before the sign-off:")
        y = self._list(pdf, y, ["•"] * len(CHECKS), CHECKS)
        y = self._paragraph(pdf, y, "Actions taken:")
        y = self._list(pdf, y, [f"{n}." for n in range(1, len(ACTIONS) + 1)], ACTIONS)
        label = "Leaver ticket: "
        pdf.text(LEFT, y, label + TICKET, size=10)
        x = LEFT + text_width(label, "regular", 10)
        pdf.link(x, y - 3, text_width(TICKET, "regular", 10), 13, TICKET_URL)
        y -= 26
        pdf.text(LEFT, y, "Screenshot of the review task in the workflow tool:", size=10)
        if screenshot is not None:
            pdf.image(screenshot, LEFT, y - 230, 480, 220)

        pdf.new_page()
        self._furniture(pdf, 4, logo)
        if scan is not None:
            pdf.image(scan, 40, 60, pdf.width - 80, pdf.height - 140)

        if self.attachments:
            pdf.attach("approval_SAMPLE.pdf", self._approval(), "Approval of exception EXC-2026-031")
            pdf.attach("note_SAMPLE.txt", b"Reviewed together with the CISO office on 2026-10-03.\n", "Review note")
        return save_bytes(pdf)

    @staticmethod
    def _approval() -> bytes:
        pdf = SimplePdf(title="Approval EXC-2026-031 (SAMPLE)")
        pdf.new_page()
        pdf.text(LEFT, pdf.height - 72, "Exception approval", font="bold", size=16)
        pdf.text(LEFT, pdf.height - 100, "Exception EXC-2026-031 for account fmul is approved until 2026-12-31.",
                 size=10)
        pdf.text(LEFT, pdf.height - 116, "Approved by: CISO office, 2026-09-29", size=10)
        return save_bytes(pdf)

    def create(self, target: Union[str, Path]) -> Path:
        path = Path(target)
        if path.suffix.lower() != ".pdf":
            path = path / self.name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(self.make())
        return path
