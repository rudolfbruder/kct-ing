"""PdfParseContext: the working state the parse steps share, page by page.

Every step reads what the steps before it left and adds its own part. Elements are claimed
in order: repeated lines (headers and footers) first, then tables take their words, and
what is left becomes lines for headings and paragraphs. A Block is one piece of content
before it gets its id; ParseSections turns Blocks into the JSON's blocks.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Set, Tuple

from app.Domain.Evidence.Data.structured_document import (AttachmentData, FormFieldData, LinkData, OutlineEntryData,
                                                          PageData, RepeatedImageData, RepeatedLineData, SectionData)
from app.Domain.Evidence.Parsers.Pdf.pdf_layout import DocumentLayout, Word, r1


@dataclass
class Line:
    page: int
    words: List[Word]

    @property
    def text(self) -> str:
        return " ".join(w.text for w in self.words)

    @property
    def top(self) -> float:
        return min(w.top for w in self.words)

    @property
    def bottom(self) -> float:
        return max(w.bottom for w in self.words)

    @property
    def x0(self) -> float:
        return min(w.x0 for w in self.words)

    @property
    def x1(self) -> float:
        return max(w.x1 for w in self.words)

    @property
    def size(self) -> float:
        sizes: Dict[float, int] = {}
        for w in self.words:
            sizes[w.size] = sizes.get(w.size, 0) + len(w.text)
        return max(sizes.items(), key=lambda item: (item[1], item[0]))[0]

    @property
    def bold(self) -> bool:
        return all(w.bold for w in self.words)

    def segments(self) -> List[List[Word]]:
        """Groups of words separated by a gap wider than the letter size (table columns)."""
        groups: List[List[Word]] = []
        for word in self.words:
            if groups and word.x0 - groups[-1][-1].x1 <= max(word.size, groups[-1][-1].size) * 1.0:
                groups[-1].append(word)
            else:
                groups.append([word])
        return groups


def make_lines(words: Sequence[Word], page: int) -> List[Line]:
    lines: List[Line] = []
    for word in sorted(words, key=lambda w: (w.bottom, w.x0)):
        if lines and abs(lines[-1].words[0].bottom - word.bottom) <= max(1.0, 0.3 * word.size):
            lines[-1].words.append(word)
        else:
            lines.append(Line(page, [word]))
    for line in lines:
        line.words.sort(key=lambda w: w.x0)
    lines.sort(key=lambda l: (l.top, l.x0))
    return lines


def plain(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def bbox(x0: float, top: float, x1: float, bottom: float) -> List[float]:
    return [r1(x0), r1(top), r1(x1), r1(bottom)]


@dataclass
class Block:
    kind: str                       # paragraph, table, image, heading
    page: int
    top: float
    x0: float
    data: dict
    level: int = 0                  # headings only
    title: str = ""                 # headings only
    pages: List[int] = field(default_factory=list)


@dataclass
class PdfParseContext:
    data: bytes
    name: str
    layout: DocumentLayout
    prefix: str = ""                         # where this document's files go ("" or "attachments/1_x.pdf.parts/")
    depth: int = 0                           # attachments inside attachments
    lines: Dict[int, List[Line]] = field(default_factory=dict)        # page number -> its lines
    furniture: Set[int] = field(default_factory=set)                  # id() of repeated lines
    with_text: Set[int] = field(default_factory=set)                  # pages with text of their own
    scanned: Set[int] = field(default_factory=set)
    blocks: List[Block] = field(default_factory=list)                 # reading order
    assets: Dict[str, bytes] = field(default_factory=dict)
    warnings: List[str] = field(default_factory=list)
    metadata: Dict[str, str] = field(default_factory=dict)
    outline: List[OutlineEntryData] = field(default_factory=list)
    pages: List[PageData] = field(default_factory=list)
    repeated_lines: List[RepeatedLineData] = field(default_factory=list)
    repeated_images: List[RepeatedImageData] = field(default_factory=list)
    sections: Dict[str, SectionData] = field(default_factory=dict)
    sections_from: str = "pages"
    section_starts: List[Tuple[int, float, str]] = field(default_factory=list)   # (page, top, key), reading order
    links: List[LinkData] = field(default_factory=list)
    form_fields: List[FormFieldData] = field(default_factory=list)
    attachments: List[AttachmentData] = field(default_factory=list)
    body_size: float = 10.0

    def section_at(self, page: int, top: float) -> Optional[str]:
        """Key of the section that holds this place: the last one that starts on or before it
        (the same rule ParseSections uses for blocks); "front_matter" or None before the first."""
        found = "front_matter" if "front_matter" in self.sections else None
        for start_page, start_top, key in self.section_starts:
            if (start_page, start_top) <= (page, top + 0.5):
                found = key
        return found

    def content_lines(self, page: Optional[int] = None) -> List[Line]:
        """Lines that are not repeated headers or footers (of one page, or of all pages)."""
        numbers = [page] if page is not None else sorted(self.lines)
        return [l for n in numbers for l in self.lines.get(n, []) if id(l) not in self.furniture]
