"""EvidenceInputParser: what every evidence parser offers (Laravel: an interface in Contracts/).

A parser turns one evidence file into StructuredDocumentData (one generic schema for every
kind of file). parse() is the same for every parser: it runs the parse_* methods in this
order, each on a shared context, and every concrete parser (PdfEvidenceInputParser; later
Word, Excel, email) implements each method, usually by calling one step class:

    1. parse_metadata           file facts, title/author, bookmarks, the list of pages
    2. parse_repeated_content   running headers, footers and logos: listed once, left out
    3. parse_images             pictures (saved as files) and scanned pages
    4. parse_tables             tables (claim their text first, so it is not read twice)
    5. parse_headings           what is left: headings ...
    6. parse_lists              ... bulleted and numbered lists ...
    7. parse_paragraphs         ... and paragraphs
    8. parse_sections           blocks grouped into sections, keyed by their title
    9. parse_links              web links, with their text and the block they are in
   10. parse_form_fields        fillable form fields and what was filled in
   11. parse_attachments        files inside the file, parsed the same way when possible

The order matters: a step only sees what the steps before it left.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Tuple

from app.Domain.Evidence.Data.structured_document import ParsedEvidence


class EvidenceInputParser(ABC):
    extensions: Tuple[str, ...] = ()          # lower case, with the dot: (".pdf",)

    def supports(self, file_name: str) -> bool:
        return Path(file_name).suffix.lower() in self.extensions

    def parse(self, data: bytes, file_name: str) -> ParsedEvidence:
        return self.run(self.start(data, Path(file_name).name))

    def run(self, context: Any) -> ParsedEvidence:
        """Every step, in the order above, on a context made by start()."""
        self.parse_metadata(context)
        self.parse_repeated_content(context)
        self.parse_images(context)
        self.parse_tables(context)
        self.parse_headings(context)
        self.parse_lists(context)
        self.parse_paragraphs(context)
        self.parse_sections(context)
        self.parse_links(context)
        self.parse_form_fields(context)
        self.parse_attachments(context)
        return self.finish(context)

    @abstractmethod
    def start(self, data: bytes, file_name: str) -> Any:
        """Read the file and return the context the steps share."""

    @abstractmethod
    def parse_metadata(self, context: Any) -> None: ...

    @abstractmethod
    def parse_repeated_content(self, context: Any) -> None: ...

    @abstractmethod
    def parse_images(self, context: Any) -> None: ...

    @abstractmethod
    def parse_tables(self, context: Any) -> None: ...

    @abstractmethod
    def parse_headings(self, context: Any) -> None: ...

    @abstractmethod
    def parse_lists(self, context: Any) -> None: ...

    @abstractmethod
    def parse_paragraphs(self, context: Any) -> None: ...

    @abstractmethod
    def parse_sections(self, context: Any) -> None: ...

    @abstractmethod
    def parse_links(self, context: Any) -> None: ...

    @abstractmethod
    def parse_form_fields(self, context: Any) -> None: ...

    @abstractmethod
    def parse_attachments(self, context: Any) -> None: ...

    @abstractmethod
    def finish(self, context: Any) -> ParsedEvidence:
        """Build the document from the context."""
