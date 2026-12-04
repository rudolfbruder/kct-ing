"""StructuredDocumentData: one evidence file as structured JSON (`kct.evidence-structure/1`).

Made by an EvidenceInputParser (app/Domain/Evidence/Contracts/evidence_input_parser.py), for
example PdfEvidenceInputParser. The same file always gives the same data. The format is
described for people in docs/contracts/evidence_structure.v1.md; its JSON Schema is
docs/contracts/evidence_structure.v1.json (made from these classes, a test keeps it equal).

    document = kct.evidence.parse_evidence.execute(Path("EV-07.pdf"))
    document.sections["2_access_list"].blocks[0].rows
    document.model_dump(mode="json")          the JSON as a dict

Positions (bbox, column_edges) are PDF points from the top-left corner: [x0, top, x1, bottom].
Field order is the order of the keys in the JSON.
"""
from __future__ import annotations

from typing import Annotated, Dict, List, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field

SCHEMA = "kct.evidence-structure/1"

Box = List[float]


class _Data(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --- blocks: the content of a section ------------------------------------------------------

class ParagraphBlockData(_Data):
    id: str                                  # "p3.b2": page 3, 2nd block that starts on that page
    type: Literal["paragraph"] = "paragraph"
    page: int
    text: str                                # the lines of the file, joined with "\n"
    bbox: Box


class HeadingBlockData(_Data):
    """A heading inside a section (when sections come from bookmarks and it has no bookmark)."""
    id: str
    type: Literal["heading"] = "heading"
    page: int
    text: str
    level: int
    bbox: Box


class TableBlockData(_Data):
    id: str
    type: Literal["table"] = "table"
    page: int
    pages: List[int]                         # every page the table is on
    bbox: Box                                # on the first page
    detected_by: str                         # ruled_grid | aligned_columns
    columns: int
    header: Optional[List[str]]              # None when the first row is not a header
    rows: List[List[str]]
    column_edges: List[float]


class ImageBlockData(_Data):
    id: str
    type: Literal["image"] = "image"
    page: int
    file: Optional[str]                      # relative to structure.json; None when it cannot be saved
    format: Optional[str] = None             # png | jpg | jp2
    width_px: Optional[int] = None
    height_px: Optional[int] = None
    bbox: Box
    scan: bool = False                       # the picture of a scanned page


class ListItemData(_Data):
    marker: str                              # as in the file: "•", "-", "1.", "a)", ...
    text: str                                # the item without its marker; wrapped lines joined with a space
    level: int = 1                           # 2 and more for items indented under others


class ListBlockData(_Data):
    """A bulleted or numbered list (at least two items)."""
    id: str
    type: Literal["list"] = "list"
    page: int
    ordered: bool                            # numbers or letters; False for bullets
    items: List[ListItemData]
    bbox: Box


BlockData = Annotated[Union[ParagraphBlockData, HeadingBlockData, TableBlockData, ImageBlockData, ListBlockData],
                      Field(discriminator="type")]


# --- the document --------------------------------------------------------------------------

class SectionData(_Data):
    title: str
    level: int                               # 1 = top; 0 for front_matter
    parent: Optional[str]                    # key of the enclosing section
    source: str                              # bookmark | heading | page | start
    pages: List[int]                         # [first, last]
    blocks: List[BlockData]


class LinkData(_Data):
    """A web link in the file: where it goes, and the text it sits on."""
    uri: str
    page: int
    text: str                                # the words under the link ("" when it is on a picture or empty space)
    bbox: Box
    section: Optional[str]                   # key of the section it is in
    block: Optional[str]                     # id of the block it is in, when it is inside one


class FormFieldData(_Data):
    """A fillable field of the PDF's form and what was filled in."""
    name: str                                # full field name, parts joined with "."
    type: str                                # text | checkbox | radio | choice | signature | button
    value: Optional[str]                     # the text or choice; the state of a box ("Yes", "Off")
    checked: Optional[bool]                  # check boxes and radio buttons only
    page: Optional[int]
    bbox: Optional[Box]
    section: Optional[str]


class OutlineEntryData(_Data):
    title: str
    level: int
    page: Optional[int]


class PageData(_Data):
    number: int
    width: float
    height: float
    words: int
    images: int
    text_layer: bool
    scanned: bool


class RepeatedLineData(_Data):
    text: str
    variants: int
    position: str                            # top | bottom
    pages: List[int]


class RepeatedImageData(_Data):
    file: Optional[str]
    format: Optional[str] = None
    width_px: Optional[int] = None
    height_px: Optional[int] = None
    pages: List[int]


class AttachmentData(_Data):
    name: str
    kind: str                                # extension, lower case
    file: str
    size_bytes: int
    sha256: str
    page: Optional[int]                      # page of the paperclip; None for a file of the whole PDF
    description: str
    status: str                              # parsed | not_parsed | failed
    document: Optional["StructuredDocumentData"]
    note: Optional[str] = None


class StructuredDocumentData(_Data):
    schema_: str = Field(SCHEMA, alias="schema")
    parser: str
    file: str
    kind: str
    sha256: str
    size_bytes: int
    page_count: int
    text_layer: bool
    scanned_pages: List[int]
    metadata: Dict[str, str]
    outline: List[OutlineEntryData]
    sections_from: str                       # bookmarks | headings | pages
    pages: List[PageData]
    repeated_lines: List[RepeatedLineData]
    repeated_images: List[RepeatedImageData]
    sections: Dict[str, SectionData]
    links: List[LinkData] = Field(default_factory=list)
    form_fields: List[FormFieldData] = Field(default_factory=list)
    attachments: List[AttachmentData]
    warnings: List[str]

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    def to_json(self) -> dict:
        """The JSON as a dict, keys in contract order."""
        return self.model_dump(mode="json", by_alias=True)

    def blocks(self, type: Optional[str] = None) -> List[BlockData]:
        """Every block of every section, in reading order; only one type when given."""
        found = [b for s in self.sections.values() for b in s.blocks]
        return [b for b in found if type is None or b.type == type]


AttachmentData.model_rebuild()


class ParsedEvidence(BaseModel):
    """What a parser returns: the document, and the files it refers to (pictures, attachments)."""
    document: StructuredDocumentData
    assets: Dict[str, bytes] = Field(default_factory=dict)       # relative path -> bytes
