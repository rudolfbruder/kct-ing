"""PdfEvidenceInputParser: turns a PDF into StructuredDocumentData. No AI is used.

    parsed = PdfEvidenceInputParser().parse(pdf_bytes, "EV-07.pdf")
    parsed.document     the JSON, as StructuredDocumentData (every page is a part "p<n>")
    parsed.assets       files the JSON points to: {"images/p3_1.png": bytes, ...}
    parsed.found        files embedded in the PDF; ParseEvidence parses them by their own kind

pdfplumber reads the pages (text lines, tables, pictures, links). pypdf reads the rest
(bookmarks, form fields, embedded files, picture bytes). This class only decides what each
line is and puts the blocks into sections.

Known limits: tables without drawn borders come out as paragraphs, a table that runs over
two pages is two tables, and lists stay paragraphs.
"""
from __future__ import annotations

import hashlib
import io
from collections import Counter
from pathlib import Path
from typing import Dict, List, NamedTuple, Optional

import pdfplumber
from pypdf import PdfReader

from app.Domain.Evidence.Contracts.evidence_input_parser import EvidenceInputParser
from app.Domain.Evidence.Data.structured_document import (
    AttachmentLocationData, BlockData, FormFieldData, FoundAttachmentData, ImageBlockData, LinkData, OutlineEntryData,
    ParsedEvidenceData, PartData, SectionData, StructuredDocumentData, TableBlockData, TableRowData, TextBlockData)
from app.Domain.Evidence.Enums import AttachmentLocationKind, EvidenceKind, PartKind
from app.Domain.Evidence.Exceptions import InvalidEvidenceError
from app.Support.text import slug, unique

HEADING_SIZE = 1.15          # a heading is at least 15% bigger than the body text
HEADING_MAX_LENGTH = 100     # a longer bold line is a bold paragraph, not a heading
PARAGRAPH_GAP = 0.8          # a gap bigger than 0.8 x the letter size starts a new paragraph
FORM_FIELD_TYPES = {"/Tx": "text", "/Btn": "button", "/Ch": "choice", "/Sig": "signature"}


class SectionStart(NamedTuple):
    """Where a section begins: a page, and how far down that page."""
    page: int
    top: float
    title: str
    level: int


class PdfEvidenceInputParser(EvidenceInputParser):
    kind = EvidenceKind.PDF
    extensions = (".pdf",)

    def parse(self, data: bytes, file_name: str, folder: str = "") -> ParsedEvidenceData:
        name = Path(file_name).name
        try:
            reader = PdfReader(io.BytesIO(data))
            pdf = pdfplumber.open(io.BytesIO(data))
        except Exception as exc:
            raise InvalidEvidenceError(f"{name}: not a readable PDF ({exc})") from exc

        assets: Dict[str, bytes] = {}
        warnings: List[str] = []

        with pdf:
            body_size = self._body_size(pdf)
            pages = [self._page(page, reader, body_size, folder, assets) for page in pdf.pages]

        for page in pages:
            if page.scanned:
                warnings.append(f"page {page.number}: no text, only a picture (a scan?)")

        bookmarks = self._bookmarks(reader)
        sections_from, starts = self._section_starts(bookmarks, pages)
        metadata = self._metadata(reader)

        document = StructuredDocumentData(
            kind=EvidenceKind.PDF,
            file=name,
            sha256=hashlib.sha256(data).hexdigest(),
            size_bytes=len(data),
            title=metadata.get("title") or _first_heading(pages),
            metadata=metadata,
            outline=[OutlineEntryData(title=b.title, level=b.level, page=b.page or None) for b in bookmarks],
            sections_from=sections_from,
            sections=self._sections(starts, pages, sections_from),
            parts=pages,
            form_fields=self._form_fields(reader),
            warnings=warnings,
        )
        return ParsedEvidenceData(document=document, assets=assets, found=self._embedded_files(reader, warnings))

    # --- One page ------------------------------------------------------------------------------

    def _page(self, page, reader: PdfReader, body_size: float, folder: str, assets: Dict[str, bytes]) -> PartData:
        # Tables are read first and cut out of the page, so their text is not read again as paragraphs.
        tables = page.find_tables()
        text_page = page
        for table in tables:
            text_page = text_page.outside_bbox(table.bbox)

        blocks: List[BlockData] = []
        blocks += [self._table(table) for table in tables]
        blocks += self._text_blocks(text_page.extract_text_lines(return_chars=True), body_size)
        blocks += self._images(page, reader, folder, assets)

        # Reading order is top to bottom; ids are given after sorting: p3.b2 = page 3, block 2.
        blocks.sort(key=lambda block: block.bbox[1])
        for index, block in enumerate(blocks, 1):
            block.id = f"p{page.page_number}.b{index}"

        # Table rows get their ids now that the table's own id is known.
        for block in blocks:
            if block.type == "table":
                for number, row in enumerate(block.rows):
                    row.id = f"{block.id}.r{number}"

        return PartData(id=f"p{page.page_number}", kind=PartKind.PAGE, number=page.page_number,
                        width=round(page.width, 1), height=round(page.height, 1),
                        scanned=self._is_scan(page, blocks), blocks=blocks, links=self._links(page))

    @staticmethod
    def _table(table) -> TableBlockData:
        # extract() gives the text of table.rows in the same order, so each row keeps its box.
        rows = []
        for row, cells in zip(table.rows, table.extract()):
            rows.append(TableRowData(id="", cells=[" ".join((cell or "").split()) for cell in cells],
                                     bbox=_round(row.bbox)))
        return TableBlockData(id="", rows=rows, bbox=_round(table.bbox))

    def _text_blocks(self, lines: List[dict], body_size: float) -> List[TextBlockData]:
        # A heading stands alone. Other lines are joined into a paragraph until a bigger gap.
        blocks: List[TextBlockData] = []
        paragraph: List[dict] = []
        for line in lines:
            level = self._heading_level(line, body_size)
            if level:
                blocks += _paragraph(paragraph)
                paragraph = []
                blocks.append(TextBlockData(id="", type="heading", text=line["text"], level=level,
                                            bbox=_round(_bbox(line))))
                continue
            if paragraph and line["top"] - paragraph[-1]["bottom"] > PARAGRAPH_GAP * _letter_size(line):
                blocks += _paragraph(paragraph)
                paragraph = []
            paragraph.append(line)
        blocks += _paragraph(paragraph)
        return blocks

    @staticmethod
    def _heading_level(line: dict, body_size: float) -> Optional[int]:
        # Much bigger text is level 1, bigger text level 2, a short line all in bold level 3.
        size = _letter_size(line)
        if size >= body_size * HEADING_SIZE * HEADING_SIZE:
            return 1
        if size >= body_size * HEADING_SIZE:
            return 2
        if not _all_bold(line):
            return None
        text = line["text"]
        if len(text) > HEADING_MAX_LENGTH or text.endswith((":", ".", ",")):
            return None
        return 3

    @staticmethod
    def _body_size(pdf) -> float:
        # The letter size used most in the document is the size of normal text.
        sizes = Counter(round(char["size"]) for page in pdf.pages for char in page.chars)
        if not sizes:
            return 10.0
        return sizes.most_common(1)[0][0]

    @staticmethod
    def _images(page, reader: PdfReader, folder: str, assets: Dict[str, bytes]) -> List[ImageBlockData]:
        # pdfplumber knows where a picture is, pypdf has its bytes; both use the same name for it.
        try:
            pictures = {Path(image.name).stem: image for image in reader.pages[page.page_number - 1].images}
        except Exception:
            pictures = {}    # pictures pypdf cannot decode are listed without a file

        blocks = []
        for number, image in enumerate(page.images, 1):
            box = _round(_bbox(image))
            picture = pictures.get(image.get("name", ""))
            if picture is None:
                blocks.append(ImageBlockData(id="", file=None, bbox=box))
                continue
            file = f"{folder}images/p{page.page_number}_{number}{Path(picture.name).suffix}"
            assets[file] = picture.data
            width, height = image.get("srcsize") or (None, None)     # the picture's own size in pixels
            blocks.append(ImageBlockData(id="", file=file, sha256=hashlib.sha256(picture.data).hexdigest(),
                                         width=_pixels(width), height=_pixels(height), bbox=box))
        return blocks

    @staticmethod
    def _is_scan(page, blocks: List[BlockData]) -> bool:
        # A scan is a picture over half the page with no text on it. A header or footer may still be around it.
        for block in blocks:
            if block.type != "image" or _area(block.bbox) <= page.width * page.height / 2:
                continue
            if not (page.within_bbox(block.bbox).extract_text() or "").strip():
                return True
        return False

    @staticmethod
    def _links(page) -> List[LinkData]:
        links = []
        for link in page.hyperlinks:
            if not link.get("uri"):
                continue
            text = page.within_bbox(_bbox(link)).extract_text() or ""
            links.append(LinkData(uri=link["uri"], text=text.strip(), bbox=_round(_bbox(link))))
        return links

    # --- Sections ------------------------------------------------------------------------------

    @staticmethod
    def _bookmarks(reader: PdfReader) -> List[SectionStart]:
        # Bookmarks are nested lists in pypdf; a list inside the list holds the children of the item before it.
        found: List[SectionStart] = []

        def walk(items, level: int) -> None:
            for item in items:
                if isinstance(item, list):
                    walk(item, level + 1)
                    continue
                found.append(bookmark(item, level))

        def bookmark(item, level: int) -> SectionStart:
            title = str(item.title).strip()
            index = reader.get_destination_page_number(item)
            if index is None or index < 0:
                return SectionStart(page=0, top=0.0, title=title, level=level)    # points nowhere
            if item.top is None:
                return SectionStart(page=index + 1, top=0.0, title=title, level=level)
            # PDF counts from the bottom of the page, pdfplumber from the top.
            top = float(reader.pages[index].mediabox.height) - float(item.top)
            return SectionStart(page=index + 1, top=top, title=title, level=level)

        try:
            walk(reader.outline, 1)
        except Exception:
            return []
        return found

    @staticmethod
    def _section_starts(bookmarks: List[SectionStart], pages: List[PartData]):
        # Bookmarks are the author's own sections, so they win. Without them, headings; without those, pages.
        starts = [b for b in bookmarks if b.page]
        if starts:
            return "bookmarks", sorted(starts)

        starts = [SectionStart(page.number, block.bbox[1], block.text, block.level)
                  for page in pages for block in page.blocks if block.type == "heading"]
        if starts:
            return "headings", starts

        return "parts", [SectionStart(page.number, 0.0, f"Page {page.number}", 1) for page in pages]

    @staticmethod
    def _sections(starts: List[SectionStart], pages: List[PartData], sections_from: str) -> Dict[str, SectionData]:
        # Each block belongs to the last section that starts above it. Blocks before the first section
        # go to "front_matter".
        used: Dict[str, int] = {}
        keys = []
        for start in starts:
            key = f"page_{start.page}" if sections_from == "parts" else slug(start.title)
            keys.append(unique(key, used))

        sections = {key: SectionData(title=start.title, level=start.level, part=f"p{start.page}", blocks=[])
                    for key, start in zip(keys, starts)}
        front_matter: List[str] = []

        for page in pages:
            for block in page.blocks:
                key = _section_of(keys, starts, page.number, block.bbox[1])
                if key is None:
                    front_matter.append(block.id)
                    continue
                sections[key].blocks.append(block.id)

        if not front_matter:
            return sections
        front = SectionData(title="Front matter", level=0, part="p1", blocks=front_matter)
        return {"front_matter": front, **sections}

    # --- The rest of the document --------------------------------------------------------------

    @staticmethod
    def _metadata(reader: PdfReader) -> Dict[str, str]:
        # "/Author" becomes "author"; empty and non-text values are left out.
        metadata = {}
        for key, value in (reader.metadata or {}).items():
            if isinstance(value, str) and value.strip():
                metadata[key.lstrip("/").lower()] = value.strip()
        return metadata

    @staticmethod
    def _form_fields(reader: PdfReader) -> List[FormFieldData]:
        fields = []
        for name, field in (reader.get_fields() or {}).items():
            value = field.get("/V")
            if value is not None:
                value = str(value).lstrip("/")      # a ticked box is "/Yes" in the PDF
            fields.append(FormFieldData(name=name, type=FORM_FIELD_TYPES.get(field.get("/FT"), "other"), value=value))
        return fields

    @staticmethod
    def _embedded_files(reader: PdfReader, warnings: List[str]) -> List[FoundAttachmentData]:
        # The files embedded in the PDF are handed back; ParseEvidence saves and parses them.
        try:
            items = list(reader.attachment_list)
        except Exception as exc:
            warnings.append(f"the list of embedded files cannot be read ({exc})")
            return []

        found = []
        for index, item in enumerate(items, 1):
            location = AttachmentLocationData(kind=AttachmentLocationKind.PDF_EMBEDDED, index=index)
            found.append(FoundAttachmentData(name=str(item.name), data=bytes(item.content or b""), location=location))
        return found


def _paragraph(lines: List[dict]) -> List[TextBlockData]:
    """The lines as one paragraph block; nothing when there are no lines."""
    if not lines:
        return []
    box = (min(line["x0"] for line in lines), lines[0]["top"], max(line["x1"] for line in lines), lines[-1]["bottom"])
    text = "\n".join(line["text"] for line in lines)
    return [TextBlockData(id="", type="paragraph", text=text, bbox=_round(box))]


def _section_of(keys: List[str], starts: List[SectionStart], page: int, top: float) -> Optional[str]:
    """The key of the last section that starts at or above this place on the page."""
    found = None
    for key, start in zip(keys, starts):
        if (start.page, start.top) > (page, top + 0.5):    # 0.5: a heading starts its own section
            break
        found = key
    return found


def _first_heading(pages: List[PartData]) -> Optional[str]:
    for page in pages:
        for block in page.blocks:
            if block.type == "heading":
                return block.text
    return None


def _pixels(value) -> Optional[int]:
    return int(value) if value else None


def _letter_size(line: dict) -> float:
    sizes = [char["size"] for char in line["chars"] if char["text"].strip()]
    if not sizes:
        return 0.0
    return round(max(sizes))


def _all_bold(line: dict) -> bool:
    letters = [char for char in line["chars"] if char["text"].strip()]
    return bool(letters) and all("bold" in char["fontname"].lower() for char in letters)


def _bbox(item: dict):
    return item["x0"], item["top"], item["x1"], item["bottom"]


def _round(box) -> List[float]:
    return [round(float(value), 1) for value in box]


def _area(box: List[float]) -> float:
    return (box[2] - box[0]) * (box[3] - box[1])
