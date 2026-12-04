"""Bucket: one folder per document, holding only PDFs and pictures: the document as PDF, and
everything inside it (embedded files, email attachments) as PDF or as a picture.

    item = BucketConverter().convert(Path("EV-07.docx"), Path("storage/converted/20261120-1015"))
    item.folder          # .../20261120-1015/EV-07/       the bucket
    item.output          # .../EV-07/EV-07.pdf
    item.children        # what was inside, each an item (with its own children)

The layout is flat; the number says where a file came from:

    EV-07/
      EV-07.pdf                     the document
      01_User list.pdf              1st file inside it (Excel, as PDF)
      02_Signed review.pdf          2nd (a PDF, as it is)
      03_Approval email.pdf         3rd (an Outlook email, as PDF)
      03.01_scan.png                ... and the 1st attachment of that email (a picture, as it is)
      04_Reviewer notes.pdf         4th (a Word document, as PDF)
      04.01_checklist.pdf           ... and the 1st file inside it (text, as PDF)
      manifest.json                 every file: where it came from, how it was made

What becomes what:

    Word .docx, Excel .xlsx/.xlsm, Outlook .msg, text (.txt .csv ...)   -> PDF, always (no package needed)
    PDF                                                                 -> kept as it is
    pictures (.png .jpg .gif .bmp .tif)                                 -> kept as they are
    old Office (.doc .xls .ppt), .pptx, .rtf, OpenDocument             -> PDF when LibreOffice is
                                                                           installed, else skipped
    anything else, and embedded objects that are not files (equations)  -> skipped: listed in the
                                                                           app and manifest.json, no file

Files inside Word documents and emails are taken out and converted too (up to MAX_DEPTH levels).
Excel files are converted with LibreOffice when it is installed (exact layout), else builtin.
A broken file never stops the rest; it is listed as failed, with the reason.
"""
from __future__ import annotations

import csv
import io
import json
import re
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

from app.Domain.Evidence.Services import libreoffice, msg_builtin, xlsx_builtin
from app.Domain.Evidence.Services.docx_attachments import embedded_files
from app.Domain.Evidence.Services.docx_builtin import Para, Run, TableBlock, render
from app.Domain.Evidence.Services.docx_converter import DocxConverter

MAX_DEPTH = 3          # e.g. a Word file in an email in a Word file
MAX_FILES = 300        # per bucket

# What happened to each file.
CONVERTED = "converted"      # made into a PDF
PDF = "pdf"                  # a PDF already: kept
IMAGE = "image"              # a picture: kept
SKIPPED = "skipped"          # not a PDF and cannot become one here: listed, not saved
FAILED = "failed"

IMAGES = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tif", ".tiff"}
TEXT = {".txt", ".csv", ".log", ".md", ".json", ".xml", ".html", ".htm", ".eml"}
EXCEL = {".xlsx", ".xlsm"}
LIBREOFFICE_ONLY = {".doc", ".xls", ".ppt", ".pptx", ".rtf", ".odt", ".ods", ".odp", ".vsd", ".vsdx"}


@dataclass
class BucketItem:
    name: str                          # the file name (original, from the document when known)
    status: str                        # converted, pdf, image, skipped, failed
    output: Optional[Path] = None      # the PDF or picture in the bucket
    engine: str = ""                   # how the PDF was made
    error: str = ""                    # why skipped or failed
    label: str = ""                    # "", "03", "03.01"
    folder: Optional[Path] = None      # the bucket (only on the top item)
    children: List["BucketItem"] = field(default_factory=list)

    @property
    def pdf(self) -> Optional[Path]:
        return self.output if self.output is not None and self.output.suffix.lower() == ".pdf" else None

    def walk(self):
        """This item and every item inside it, depth first."""
        yield self
        for child in self.children:
            yield from child.walk()

    def as_dict(self, base: Optional[Path] = None) -> dict:
        output = None
        if self.output is not None:
            output = self.output.relative_to(base).as_posix() if base else str(self.output)
        return {"label": self.label, "name": self.name, "status": self.status, "file": output,
                "engine": self.engine, "note": self.error, "inside": [c.as_dict(base) for c in self.children]}


def safe_name(name: str, default: str = "document") -> str:
    """A file name without folders or odd characters (Windows-safe)."""
    name = Path(name.replace("\\", "/")).name
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .")
    return name[:150] or default


class BucketConverter:
    def __init__(self, docx: Optional[DocxConverter] = None, use_libreoffice: Optional[bool] = None) -> None:
        self.docx = docx or DocxConverter()
        # LibreOffice for Excel and old Office files; None = when installed
        self.use_libreoffice = use_libreoffice
        self._count = 0

    def supported(self, name: str) -> bool:
        """True when a file of this kind can be the start of a bucket."""
        suffix = Path(name).suffix.lower()
        return suffix in {".docx", ".msg", ".pdf"} | EXCEL | TEXT | IMAGES or (
            suffix in LIBREOFFICE_ONLY and self._libreoffice())

    def convert(self, source: Path, root: Path) -> BucketItem:
        """Make the bucket of one file under root (root/<file name>/)."""
        source = Path(source)
        return self.convert_bytes(source.name, source.read_bytes(), root)

    def convert_bytes(self, name: str, data: bytes, root: Path) -> BucketItem:
        """The same for an uploaded file (its name and bytes)."""
        name = safe_name(name)
        folder = self._free(Path(root) / safe_name(Path(name).stem))
        folder.mkdir(parents=True)
        self._count = 0
        with tempfile.TemporaryDirectory() as work:
            item = self._item(name, data, "", folder, Path(work), depth=0)
        item.folder = folder
        (folder / "manifest.json").write_text(
            json.dumps(item.as_dict(folder), indent=2, ensure_ascii=False), encoding="utf-8")
        return item

    # --- one file -----------------------------------------------------------------------------

    def _item(self, name: str, data: bytes, label: str, folder: Path, work: Path, depth: int) -> BucketItem:
        name = safe_name(name, default="attachment")
        stem, suffix = Path(name).stem, Path(name).suffix.lower()
        item = BucketItem(name=name, status=CONVERTED, label=label)
        self._count += 1
        if self._count > MAX_FILES:
            item.status, item.error = SKIPPED, f"more than {MAX_FILES} files in one bucket"
            return item
        target = folder / ((f"{label}_" if label else "") + stem)
        inside: list = []          # (name, bytes, known, description) of what is inside
        try:
            if suffix == ".pdf":
                item.status, item.output = PDF, self._write(_with(target, ".pdf"), data)
            elif suffix in IMAGES:
                item.status, item.output = IMAGE, self._write(_with(target, suffix), data)
            elif suffix == ".docx":
                source = self._write(work / f"{self._count}" / name, data)
                done = self.docx.convert(source, pdf=self._free(_with(target, ".pdf")))
                item.output, item.engine = done.pdf, done.engine
                inside = [(f.name, f.data, f.known, f.description) for f in embedded_files(source)]
            elif suffix == ".msg":
                email = msg_builtin.read_any(data)
                item.output = render(msg_builtin.blocks(email), self._free(_with(target, ".pdf")), email.subject or stem)
                item.engine = "builtin"
                inside = [(n, d, True, "") for n, d in email.attachments]
            elif suffix in EXCEL:
                source = self._write(work / f"{self._count}" / name, data)
                pdf = self._free(_with(target, ".pdf"))
                if self._libreoffice():
                    item.output, item.engine = libreoffice.to_pdf(source, pdf), "libreoffice"
                else:
                    item.output, item.engine = xlsx_builtin.to_pdf(source, pdf), "builtin"
            elif suffix in TEXT:
                pdf = self._free(_with(target, ".pdf"))
                item.output, item.engine = render(_text_blocks(name, data), pdf, stem), "builtin"
            elif suffix in LIBREOFFICE_ONLY:
                if not self._libreoffice():
                    item.status, item.error = SKIPPED, f"{suffix} needs LibreOffice to become a PDF; it is not installed"
                    return item
                source = self._write(work / f"{self._count}" / name, data)
                item.output, item.engine = libreoffice.to_pdf(source, self._free(_with(target, ".pdf"))), "libreoffice"
            else:
                item.status, item.error = SKIPPED, f"a {suffix or 'file without a type'}: not a document or picture"
                return item
        except Exception as exc:   # one broken file must not stop the rest
            item.status, item.error, item.output = FAILED, f"{type(exc).__name__}: {exc}", None
        for number, (child, content, known, description) in enumerate(inside, start=1):
            child_label = f"{label}.{number:02d}" if label else f"{number:02d}"
            if not known:
                item.children.append(BucketItem(name=description or "unknown object", status=SKIPPED,
                                                label=child_label, error="an embedded object that is not a file"))
            elif depth + 1 > MAX_DEPTH:
                item.children.append(BucketItem(name=child, status=SKIPPED, label=child_label,
                                                error=f"more than {MAX_DEPTH} levels deep"))
            else:
                item.children.append(self._item(child, content, child_label, folder, work, depth + 1))
        return item

    def _libreoffice(self) -> bool:
        return bool(libreoffice.binary()) if self.use_libreoffice is None else self.use_libreoffice

    @staticmethod
    def _write(path: Path, data: bytes) -> Path:
        path = BucketConverter._free(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    @staticmethod
    def _free(path: Path) -> Path:
        """path, or name_2, name_3 ... when it is taken."""
        candidate, number = path, 1
        while candidate.exists():
            number += 1
            candidate = path.with_name(f"{path.stem}_{number}{path.suffix}")
        return candidate


def _with(target: Path, suffix: str) -> Path:
    """target plus a suffix (not with_suffix: names may contain dots, e.g. 'Report v1.2')."""
    return target.with_name(target.name + suffix)


def _text_blocks(name: str, data: bytes) -> list:
    """A text file as paragraphs; a .csv as a table."""
    for codec in ("utf-8-sig", "cp1252"):
        try:
            text = data.decode(codec)
            break
        except UnicodeDecodeError:
            continue
    else:
        text = data.decode("latin-1")
    blocks: list = [Para([Run(name)], style="h1")]
    if name.lower().endswith(".csv"):
        try:
            dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
            rows = list(csv.reader(io.StringIO(text), dialect))
        except csv.Error:
            rows = list(csv.reader(io.StringIO(text)))
        if rows:
            blocks.append(TableBlock(rows[:3000]))
            return blocks
    blocks += [Para([Run(line)]) for line in text.replace("\r\n", "\n").split("\n")]
    return blocks
