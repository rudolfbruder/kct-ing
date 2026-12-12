"""StructuredDocumentData: one evidence file as JSON (`kct.evidence-structure/3`).

One schema for PDF, Word and email. A document is split into parts (the pages of a PDF; the
body, header and footer of a Word document; the body of an email), and every part lists its
blocks in reading order. Made by an EvidenceInputParser without AI: the same file always gives
the same JSON. Described for people in docs/contracts/evidence_structure.v3.md; its JSON
Schema is docs/contracts/evidence_structure.v3.json (a test keeps it equal to these classes).

    document.parts[0].blocks             what is on page 1 (or in the body), top to bottom
    document.blocks("table")             every table of the document
    document.email.sender                for an email: who sent it
    document.attachments[0].document     the parsed content of the first attachment
    document.to_json()                   the JSON as a dict

Ids: a block is "<part>.b<n>" ("p3.b2" = page 3, block 2; "body.b14"), a table row
"<block>.r<n>" (r0 is the first row, usually the column names), an attachment "a<n>", and an
attachment of an attachment "a1.a2". Boxes are [x0, top, x1, bottom] in PDF points from the
top-left corner of the page; Word and email blocks have no box.
"""
from __future__ import annotations

from typing import Dict, List, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Discriminator, Field, Tag
from typing_extensions import Annotated

from app.Domain.Evidence.Data.spreadsheet_document import SpreadsheetDocumentData
from app.Domain.Evidence.Enums import AttachmentLocationKind, EvidenceKind, FieldControl, NotParsedReason, PartKind

SCHEMA = "kct.evidence-structure/3"

Box = List[float]


class _Data(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --- Blocks ------------------------------------------------------------------------------------

class TextBlockData(_Data):
    id: str                                  # "p3.b2": page 3, 2nd block
    type: Literal["heading", "paragraph", "list_item"]
    text: str
    level: Optional[int] = None              # headings: 1 = biggest; list items: 1 = not indented
    bbox: Optional[Box] = None


class TableRowData(_Data):
    id: str                                  # "p3.b5.r2"; cell n of the row is "p3.b5.r2.c<n>", from 1
    cells: List[str]
    bbox: Optional[Box] = None               # PDF only: where the row is on the page


class TableBlockData(_Data):
    id: str
    type: Literal["table"] = "table"
    title: Optional[str] = None              # a first row merged over the whole width (Word)
    rows: List[TableRowData]                 # r0 first: the column names when the table has them
    bbox: Optional[Box] = None


class ImageBlockData(_Data):
    id: str
    type: Literal["image"] = "image"
    file: Optional[str]                      # relative to structure.json; None when it cannot be saved
    sha256: Optional[str] = None             # of the picture's bytes: the key of the image analysis
    width: Optional[int] = None              # pixels
    height: Optional[int] = None
    alt_text: Optional[str] = None           # the description the author gave the picture
    icon: bool = False                       # only the icon Word shows for an embedded file
    bbox: Optional[Box] = None


class FieldBlockData(_Data):
    id: str
    type: Literal["field"] = "field"
    control: FieldControl
    label: str                               # the control's name, or the text in front of it
    value: Optional[str] = None              # what was chosen or typed (a date as YYYY-MM-DD)
    checked: Optional[bool] = None           # checkboxes only
    bbox: Optional[Box] = None


BlockData = Union[TextBlockData, TableBlockData, ImageBlockData, FieldBlockData]


# --- Parts -------------------------------------------------------------------------------------

class LinkData(_Data):
    uri: str
    text: str                                # the words under the link
    bbox: Optional[Box] = None


class PartData(_Data):
    id: str                                  # "p3" for page 3; "body", "header", "footer"
    kind: PartKind
    number: Optional[int] = None             # pages: 1, 2, ...
    width: Optional[float] = None            # pages, in points
    height: Optional[float] = None
    scanned: bool = False                    # a page with no text, only a big picture
    blocks: List[BlockData]
    links: List[LinkData] = Field(default_factory=list)


# --- The rest of a document --------------------------------------------------------------------

class SectionData(_Data):
    title: str
    level: int
    part: str                                # id of the part the section starts in
    blocks: List[str]                        # ids of the blocks in this section, in reading order


class OutlineEntryData(_Data):
    title: str
    level: int
    page: Optional[int]


class FormFieldData(_Data):
    """A field of a fillable PDF form (Word controls are field blocks in the text instead)."""
    name: str
    type: str                                # text | button | choice | signature
    value: Optional[str]


class CommentData(_Data):
    author: str
    text: str
    block: Optional[str]                     # id of the block the comment is on


class PersonData(_Data):
    name: str
    address: str


class EmailHeaderData(_Data):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    sender: Optional[PersonData] = Field(None, alias="from")
    to: List[PersonData] = Field(default_factory=list)
    cc: List[PersonData] = Field(default_factory=list)
    bcc: List[PersonData] = Field(default_factory=list)     # only in the sender's own copy
    subject: str = ""
    sent_at: Optional[str] = None            # UTC, ISO 8601
    received_at: Optional[str] = None        # UTC, ISO 8601
    message_id: Optional[str] = None
    in_reply_to: Optional[str] = None
    importance: Optional[str] = None         # "high", "low"; None for normal


class AttachmentLocationData(_Data):
    kind: AttachmentLocationKind
    index: int                               # 1 = the first attachment of its parent
    block: Optional[str] = None              # id of the block it sits after (Word)
    target: Optional[str] = None             # the path of a linked file
    sheet: Optional[str] = None              # Excel: the sheet it is on
    anchor: Optional[str] = None             # Excel: the cells its icon covers, "H11:I13"


class AttachmentData(_Data):
    id: str                                  # "a1"; an attachment of an attachment "a1.a2"
    name: str
    kind: EvidenceKind                       # found from the content, not from the name
    file: Optional[str]                      # relative to structure.json; None for a linked file
    size_bytes: int
    sha256: Optional[str]
    location: AttachmentLocationData
    path: List[str]                          # file names from the evidence file down to this one
    source: str                              # one sentence: where it was found, for people and the assessment
    parsed: bool
    reason_code: Optional[NotParsedReason] = None
    reason: Optional[str] = None             # why it was not parsed, in words
    document: Optional["EvidenceDocument"] = None   # the child's JSON, in the schema of its kind


class StructuredDocumentData(_Data):
    schema_: str = Field(SCHEMA, alias="schema")
    kind: EvidenceKind
    file: str
    sha256: str
    size_bytes: int
    title: Optional[str]                     # the email subject, the document title, or the first heading
    metadata: Dict[str, str]
    email: Optional[EmailHeaderData] = None
    outline: List[OutlineEntryData] = Field(default_factory=list)
    sections_from: Literal["bookmarks", "headings", "parts"]
    sections: Dict[str, SectionData]
    parts: List[PartData]
    form_fields: List[FormFieldData] = Field(default_factory=list)
    comments: List[CommentData] = Field(default_factory=list)
    attachments: List[AttachmentData] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    def to_json(self) -> dict:
        return self.model_dump(mode="json", by_alias=True)

    @property
    def page_count(self) -> int:
        return sum(1 for part in self.parts if part.kind == PartKind.PAGE)

    def blocks(self, type: Optional[str] = None) -> List[BlockData]:
        """Every block of every part, in reading order; only one type when given."""
        return [b for p in self.parts for b in p.blocks if type is None or b.type == type]

    def block(self, block_id: str) -> BlockData:
        return next(b for b in self.blocks() if b.id == block_id)


# --- Any parsed evidence document: this schema, or the spreadsheet schema ------------------------

def _schema_of(value) -> str:
    """Which document class a value is, from its `schema` (a dict while reading JSON, or a model)."""
    schema = value.get("schema", value.get("schema_", "")) if isinstance(value, dict) else value.schema_
    return "spreadsheet" if str(schema).startswith("kct.spreadsheet-structure/") else "document"


EvidenceDocument = Annotated[
    Union[Annotated[StructuredDocumentData, Tag("document")], Annotated[SpreadsheetDocumentData, Tag("spreadsheet")]],
    Discriminator(_schema_of),
]

# The classes refer to each other (a document holds attachments, an attachment holds a document),
# so they are completed here, once all of them exist.
AttachmentData.model_rebuild()
StructuredDocumentData.model_rebuild()
SpreadsheetDocumentData.model_rebuild(_types_namespace={"AttachmentData": AttachmentData})


# --- What a parser hands back (not part of the JSON) ------------------------------------------

class FoundAttachmentData(BaseModel):
    """A file a parser found inside its document. ParseEvidence decides what happens with it."""
    name: str
    data: bytes = b""                        # empty for a linked file
    location: AttachmentLocationData


class ParsedEvidenceData(BaseModel):
    """What a parser returns: the document, the files it refers to, and the files found inside it."""
    document: EvidenceDocument
    assets: Dict[str, bytes] = Field(default_factory=dict)              # relative path -> bytes
    found: List[FoundAttachmentData] = Field(default_factory=list)
