"""Checks that a quote the AI gives is really in the evidence it cites.

    checker = QuoteChecker(documents)                      the documents sent with one request
    check, found_page, note = checker.check("EV-05.pdf (pages 1-50 of 120)", 12, "SD-104375 ...")

Quotes are compared after normalising both sides: lower case, every run of spaces and line
breaks as one space, table borders ("|") and Markdown marks removed, curly quotes and dashes
made plain. So a table row the PDF text gives one cell per line still matches the quote.

    PDF     the text of the cited page (pypdf, or app/Support/Pdf/pdf_lite.py without it). Split PDFs carry their real page numbers in
            the title ("(pages 49-98 of 120)"), so page 49 is the 1st page of that part.
            Found on another page: wrong_page. A part without any text (a scan): unverifiable.
    Text    the whole text (Excel and emails are sent as Markdown text).
    Image   unverifiable: there is no text to check against.
"""
from __future__ import annotations

import io
import re
from typing import Dict, List, Optional, Tuple

from app.Domain.Ai.Data.attachments import Document

PAGE_RANGE = re.compile(r"\((?:pages (\d+)-(\d+)|page (\d+)) of (\d+)\)\s*$")
_PLAIN = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-",
                        "—": "-", " ": " ", "|": " ", "*": " ", "`": " ", "#": " "})


def normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text.translate(_PLAIN)).strip().lower()


def _base(title: str) -> str:
    """Title without a trailing "(...)" part label, lower case, file name only."""
    title = re.sub(r"\s*\([^()]*\)\s*$", "", title.strip())
    return title.replace("\\", "/").rsplit("/", 1)[-1].lower()


def first_page(title: str) -> int:
    """The real page number of the 1st page of a document (1, or the start of a split range)."""
    match = PAGE_RANGE.search(title)
    if not match:
        return 1
    return int(match.group(1) or match.group(3))


class QuoteChecker:
    def __init__(self, documents: List[Document]) -> None:
        self.documents = documents
        self._pages: Dict[int, List[str]] = {}

    def document(self, cited: str) -> Optional[Document]:
        """The document a citation names: exact title first, then the same file name."""
        cited = cited.strip()
        exact = [d for d in self.documents if d.title == cited]
        if exact:
            return exact[0]
        same = [d for d in self.documents if _base(d.title) == _base(cited)]
        return same[0] if same else None

    def check(self, cited: str, page: Optional[int], quote: str) -> Tuple[str, Optional[int], str]:
        """(check, found_page, note) for one citation."""
        doc = self.document(cited)
        if doc is None:
            return "not_found", None, f'"{cited}" is not one of the documents sent'
        wanted = normalise(quote)
        if not wanted:
            return "unverifiable", None, "no quote given"
        if doc.is_image:
            return "unverifiable", None, "a picture: check it by eye"
        if doc.is_text:
            text = normalise(doc.data.decode("utf-8", "replace"))
            return ("verified", None, "") if wanted in text else ("not_found", None, "quote not in the text")

        pages = self._pdf_pages(doc)
        if not any(pages):
            return "unverifiable", None, "the PDF has no text (a scan?): check it by eye"
        start = first_page(doc.title)
        if page is not None and start <= page < start + len(pages) and wanted in pages[page - start]:
            return "verified", page, ""
        for index, text in enumerate(pages):
            if wanted in text:
                found = start + index
                if page is None:
                    return "verified", found, ""
                return "wrong_page", found, f"quote is on page {found}, not {page}"
        return "not_found", None, "quote not in the document"

    def _pdf_pages(self, doc: Document) -> List[str]:
        key = id(doc)
        if key not in self._pages:
            try:
                from app.Support.Pdf.pdf_lite import pdf_classes

                PdfReader, _ = pdf_classes()     # pypdf, or the standard-library stand-in

                reader = PdfReader(io.BytesIO(doc.data))
                self._pages[key] = [normalise(p.extract_text() or "") for p in reader.pages]
            except Exception:  # a broken PDF: nothing to check against
                self._pages[key] = []
        return self._pages[key]
