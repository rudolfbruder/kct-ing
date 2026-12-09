"""StructuredDocumentData: one evidence file as JSON (`kct.evidence-structure/2`).

Made by an EvidenceInputParser, for example PdfEvidenceInputParser. The same file always
gives the same JSON. Described for people in docs/contracts/evidence_structure.v2.md; its
JSON Schema is docs/contracts/evidence_structure.v2.json (a test keeps it equal to these classes).

    document.pages[0].blocks             what is on page 1, top to bottom
    document.sections["2_access_list"]   a section: its title, page and the ids of its blocks
    document.to_json()                   the JSON as a dict

Boxes are [x0, top, x1, bottom] in PDF points from the top-left corner of the page.
"""
from __future__ import annotations

from typing import Dict, List, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field

SCHEMA = "kct.evidence-structure/2"

Box = List[float]


class _Data(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TextBlockData(_Data):
    id: str                                  # "p3.b2": page 3, 2nd block
    type: Literal["heading", "paragraph"]
    text: str
    level: Optional[int] = None              # headings: 1 = biggest
    bbox: Box


class TableBlockData(_Data):
    id: str
    type: Literal["table"] = "table"
    rows: List[List[str]]                    # the first row is the header when the table has one
    bbox: Box


class ImageBlockData(_Data):
    id: str
    type: Literal["image"] = "image"
    file: Optional[str]                      # relative to structure.json; None when it cannot be saved
    bbox: Box


BlockData = Union[TextBlockData, TableBlockData, ImageBlockData]


class LinkData(_Data):
    uri: str
    text: str                                # the words under the link
    bbox: Box


class PageData(_Data):
    number: int
    width: float
    height: float
    scanned: bool                            # no text, only a big picture: the text is only in the picture
    blocks: List[BlockData]
    links: List[LinkData]


class SectionData(_Data):
    title: str
    level: int
    page: int
    blocks: List[str]                        # ids of the blocks in this section, in reading order


class OutlineEntryData(_Data):
    title: str
    level: int
    page: Optional[int]


class FormFieldData(_Data):
    name: str
    type: str                                # text | button | choice | signature
    value: Optional[str]


class AttachmentData(_Data):
    name: str
    file: str
    size_bytes: int
    document: Optional["StructuredDocumentData"]     # embedded PDFs are parsed the same way


class StructuredDocumentData(_Data):
    schema_: str = Field(SCHEMA, alias="schema")
    file: str
    sha256: str
    page_count: int
    metadata: Dict[str, str]
    outline: List[OutlineEntryData]
    sections_from: Literal["bookmarks", "headings", "pages"]
    sections: Dict[str, SectionData]
    pages: List[PageData]
    form_fields: List[FormFieldData]
    attachments: List[AttachmentData]
    warnings: List[str]

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    def to_json(self) -> dict:
        return self.model_dump(mode="json", by_alias=True)

    def blocks(self, type: Optional[str] = None) -> List[BlockData]:
        """Every block of every page, in reading order; only one type when given."""
        return [b for p in self.pages for b in p.blocks if type is None or b.type == type]

    def block(self, block_id: str) -> BlockData:
        return next(b for b in self.blocks() if b.id == block_id)


AttachmentData.model_rebuild()


class ParsedEvidence(BaseModel):
    """What a parser returns: the document, and the files it refers to (pictures, attachments)."""
    document: StructuredDocumentData
    assets: Dict[str, bytes] = Field(default_factory=dict)       # relative path -> bytes
