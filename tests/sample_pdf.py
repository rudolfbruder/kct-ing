"""A fake evidence PDF for the parser tests, written with reportlab (and pypdf for the attachments).

Only for tests: real evidence is read from the bucket. No real data.

    data = sample_pdf()                    bytes of EV-07 (4 pages)
    data = sample_pdf(bookmarks=False)     the same without bookmarks
    data = plain_pdf(["page 1", "page 2"]) one line of plain text per page

What is inside:
    every page  a running header and a "Page N of 4" footer, a logo
    page 1      title, headings, a paragraph, a ruled table (borders) with a wrapped cell
    page 2      the ruled table goes on (header repeated); a table without borders
    page 3      a sign-off (labels and values) with form fields over the values and a ticked box, a bulleted
                list with a wrapped item, a numbered list, a web link, a screenshot
    page 4      a scan: only a picture
    files       an approval PDF and a text note embedded in the PDF
"""
from __future__ import annotations

import io
from typing import List

from PIL import Image
from pypdf import PdfReader, PdfWriter
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

LEFT = 56
WIDTH, HEIGHT = A4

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
GRID_ROWS_PAGE_1 = 5

EXPORT_HEADER = ["Account", "Last login", "Status", "Comment"]
EXPORT_ROWS = [
    ["svc_backup", "2026-09-28", "Active", "Service account, owner IAM Operations"],
    ["jdoe", "2026-07-02", "Disabled", "Disabled on 2026-07-03 after leaver process"],
    ["akim", "2026-09-30", "Active", "-"],
    ["tmp_audit", "2026-08-14", "Locked", "Temporary account for audit"],
]
EXPORT_COLUMNS = [LEFT, 156, 246, 316]

SIGN_OFF = [("Reviewer", "M. Smith"), ("Review date", "2026-10-03")]
CHECKS = ["Every manager confirmed the accounts of their team in the workflow tool.",
          "Leavers were checked against the HR leaver list of Q3 2026; one account (jdoe) was still active "
          "and its access was removed.",
          "Exceptions were approved by the CISO office."]
ACTIONS = ["Remove the access of jdoe.", "Reduce the role of cnaa to Operator."]
TICKET = "SD-104471"
TICKET_URL = "https://servicedesk.example.com/ticket/SD-104471"
NOTE = b"Reviewed together with the CISO office on 2026-10-03.\n"


def _png(width: int, height: int, color) -> ImageReader:
    return ImageReader(Image.new("RGB", (width, height), color))


def _wrap(text: str, width: float, size: float, font: str = "Helvetica") -> List[str]:
    lines, current = [], ""
    for word in text.split():
        trial = f"{current} {word}".strip()
        if current and stringWidth(trial, font, size) > width:
            lines.append(current)
            current = word
        else:
            current = trial
    return lines + ([current] if current else [])


class _Writer:
    def __init__(self, bookmarks: bool) -> None:
        self.buffer = io.BytesIO()
        self.c = Canvas(self.buffer, pagesize=A4, invariant=1)
        self.c.setTitle("User access review Q3 2026 (SAMPLE)")
        self.bookmarks = bookmarks
        self.marks = 0
        self.logo = _png(80, 40, (255, 98, 0))

    def furniture(self, page: int) -> None:
        c = self.c
        c.setFont("Helvetica", 8)
        c.drawString(LEFT, HEIGHT - 30, "ACME Bank - Identity and Access Management (SAMPLE)")
        c.drawString(LEFT, 30, f"Page {page} of 4")
        c.drawImage(self.logo, WIDTH - LEFT - 40, HEIGHT - 44, 40, 20)

    def heading(self, y: float, title: str, size: float = 13, level: int = 1) -> float:
        self.c.setFont("Helvetica-Bold", size)
        self.c.drawString(LEFT, y, title)
        if self.bookmarks:
            self.marks += 1
            key = f"b{self.marks}"
            self.c.bookmarkPage(key, fit="XYZ", left=0, top=y + size)
            self.c.addOutlineEntry(title, key, level=level - 1)
        return y - size - 10

    def paragraph(self, y: float, text: str, size: float = 10) -> float:
        self.c.setFont("Helvetica", size)
        for line in _wrap(text, WIDTH - 2 * LEFT, size):
            self.c.drawString(LEFT, y, line)
            y -= size * 1.35
        return y - 8

    def grid(self, y: float, rows: List[List[str]]) -> float:
        columns = [LEFT, 126, 206, 286, WIDTH - LEFT]
        size, pad, start = 9, 4, y
        for index, row in enumerate(rows):
            font = "Helvetica-Bold" if index == 0 else "Helvetica"
            cells = [_wrap(t, columns[i + 1] - columns[i] - 2 * pad, size, font) for i, t in enumerate(row)]
            height = max(len(c) for c in cells) * (size + 3) + 2 * pad
            self.c.line(columns[0], y, columns[-1], y)
            self.c.setFont(font, size)
            for i, lines in enumerate(cells):
                for n, line in enumerate(lines):
                    self.c.drawString(columns[i] + pad, y - pad - size - n * (size + 3), line)
            y -= height
        self.c.line(columns[0], y, columns[-1], y)
        for x in columns:
            self.c.line(x, start, x, y)
        return y - 18

    def export(self, y: float) -> float:
        size, step = 9, 12
        for index, row in enumerate([EXPORT_HEADER] + EXPORT_ROWS):
            self.c.setFont("Helvetica-Bold" if index == 0 else "Helvetica", size)
            for i, text in enumerate(row):
                self.c.drawString(EXPORT_COLUMNS[i], y, text)
            y -= step
        return y - 14

    def items(self, y: float, markers: List[str], items: List[str], size: float = 10) -> float:
        self.c.setFont("Helvetica", size)
        for marker, item in zip(markers, items):
            self.c.drawString(LEFT + 6, y, marker)
            for line in _wrap(item, WIDTH - LEFT - (LEFT + 20), size):
                self.c.drawString(LEFT + 20, y, line)
                y -= size * 1.35
        return y - 8


def sample_pdf(bookmarks: bool = True, attachments: bool = True) -> bytes:
    w = _Writer(bookmarks)
    c = w.c
    top = HEIGHT - 72

    w.furniture(1)
    y = w.heading(top, "User Access Review Q3 2026", size=18, level=1)
    y = w.paragraph(y - 6, "This document is the evidence of the quarterly user access review of the payments "
                           "application (SAMPLE data). Every account with access was reviewed by its manager.")
    y = w.heading(y, "1. Scope", level=2)
    y = w.paragraph(y, "All 8 accounts with the roles Admin, Operator or Read only on 30 September 2026.")
    y = w.heading(y, "2. Access list", level=2)
    w.grid(y, [GRID_HEADER] + GRID_ROWS[:GRID_ROWS_PAGE_1])
    c.showPage()

    w.furniture(2)
    y = w.grid(top, [GRID_HEADER] + GRID_ROWS[GRID_ROWS_PAGE_1:])
    y = w.heading(y, "3. System export", level=2)
    y = w.paragraph(y, "Accounts as exported from the identity system on 2026-10-01:")
    w.export(y)
    c.showPage()

    w.furniture(3)
    y = w.heading(top, "4. Sign-off", level=2)
    fields = {"Reviewer": "reviewer", "Review date": "review_date"}
    for label, value in SIGN_OFF:
        c.setFont("Helvetica-Bold", 10)
        c.drawString(LEFT, y, label)
        c.setFont("Helvetica", 10)
        c.drawString(LEFT + 120, y, value)
        c.acroForm.textfield(name=fields[label], value=value, x=LEFT + 118, y=y - 3, width=200, height=14,
                             borderWidth=0, fontSize=10)
        y -= 18
    c.acroForm.checkbox(name="approved", checked=True, x=LEFT, y=y - 2, size=10, buttonStyle="check")
    y -= 30
    y = w.paragraph(y, "Checks done before the sign-off:")
    y = w.items(y, ["-"] * len(CHECKS), CHECKS)
    y = w.paragraph(y, "Actions taken:")
    y = w.items(y, ["1.", "2."], ACTIONS)
    c.setFont("Helvetica", 10)
    label = "Leaver ticket: "
    c.drawString(LEFT, y, label + TICKET)
    x = LEFT + stringWidth(label, "Helvetica", 10)
    c.linkURL(TICKET_URL, (x, y - 3, x + stringWidth(TICKET, "Helvetica", 10), y + 10), relative=0)
    y -= 26
    c.drawString(LEFT, y, "Screenshot of the review task in the workflow tool:")
    c.drawImage(_png(480, 220, (0, 0, 102)), LEFT, y - 230, 480, 220)
    c.showPage()

    w.furniture(4)
    c.drawImage(_png(420, 594, (200, 200, 200)), 40, 60, WIDTH - 80, HEIGHT - 140)
    c.showPage()
    c.save()
    data = w.buffer.getvalue()
    if not attachments:
        return data

    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(data)))
    writer.add_attachment("approval_SAMPLE.pdf", _approval())
    writer.add_attachment("note_SAMPLE.txt", NOTE)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def _approval() -> bytes:
    return plain_pdf(["Exception EXC-2026-031 for account fmul is approved until 2026-12-31."],
                     title="Exception approval")


def plain_pdf(pages: List[str], title: str = "") -> bytes:
    """One line of text per page; with a title, a bold heading above it on page 1."""
    buffer = io.BytesIO()
    c = Canvas(buffer, pagesize=A4, invariant=1)
    for number, text in enumerate(pages, 1):
        y = HEIGHT - 80
        if title and number == 1:
            c.setFont("Helvetica-Bold", 16)
            c.drawString(LEFT, y, title)
            y -= 30
        c.setFont("Helvetica", 10)
        c.drawString(LEFT, y, text)
        c.showPage()
    c.save()
    return buffer.getvalue()
