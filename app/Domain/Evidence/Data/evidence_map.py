"""EvidenceMapData: every evidence file of a case and, under it, every file found inside it.

The assessment reads this map first, so it knows what exists, where each file was found and
what could not be read, before it opens any document.

    evidence_map = kct.evidence.queries.evidence_map("IAM", "KC-0472")
    print(evidence_map.text())

    Case IAM/KC-0472: 2 evidence files, 3 attachments
    EV-07.pdf                               PDF, 4 pages
    EV-12.xlsx                              Excel, 4 sheets (1 hidden) 'Access review KC-0472'
    EV-14.docx                              Word document "Access review KC-0472"
     └ a1  approval.msg                     email 'Approval: remove access' (Mark Kral, 30.03.2026)
        ├ a1.a1  CHG-881.pdf                PDF, 1 page
        └ a1.a2  plan.vsdx                  not parsed: no parser for this kind of file
    EV-20.eml                               not parsed yet
"""
from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict

from app.Domain.Evidence.Data.spreadsheet_document import SpreadsheetDocumentData
from app.Domain.Evidence.Data.structured_document import AttachmentData
from app.Domain.Evidence.Enums import EvidenceKind

NAME_WIDTH = 40


class EvidenceMapEntryData(BaseModel):
    """One file in the map: an evidence file (id None) or an attachment ("a1", "a1.a2")."""
    model_config = ConfigDict(extra="forbid")

    id: Optional[str]
    name: str
    kind: Optional[EvidenceKind]       # None: an evidence file not parsed yet
    parsed: bool
    description: str                   # "PDF, 4 pages", "not parsed: too deep ..."
    source: Optional[str] = None       # attachments: where they were found
    children: List["EvidenceMapEntryData"] = []

    def attachment_count(self) -> int:
        return sum(1 + child.attachment_count() for child in self.children)


class EvidenceMapData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    domain: str
    case_id: str
    files: List[EvidenceMapEntryData]

    def text(self) -> str:
        """The map as an indented tree, for people and for a prompt."""
        attachments = sum(entry.attachment_count() for entry in self.files)
        lines = [f"Case {self.domain}/{self.case_id}: {len(self.files)} evidence files, {attachments} attachments"]
        for entry in self.files:
            lines.append(f"{entry.name:<{NAME_WIDTH}}{entry.description}")
            lines += _child_lines(entry.children, indent=" ")
        return "\n".join(lines)


def _child_lines(children: List[EvidenceMapEntryData], indent: str) -> List[str]:
    lines = []
    for number, child in enumerate(children, 1):
        last = number == len(children)
        label = f"{indent}{'└' if last else '├'} {child.id}  {child.name}"
        lines.append(f"{label:<{NAME_WIDTH}}{child.description}")
        lines += _child_lines(child.children, indent + ("   " if last else "│  "))
    return lines


def map_entry(document) -> EvidenceMapEntryData:
    """The map entry of a parsed evidence file, with its attachments under it."""
    return EvidenceMapEntryData(id=None, name=document.file, kind=document.kind, parsed=True,
                                description=describe(document),
                                children=[_attachment_entry(a) for a in document.attachments])


def unparsed_entry(name: str) -> EvidenceMapEntryData:
    return EvidenceMapEntryData(id=None, name=name, kind=None, parsed=False, description="not parsed yet")


def _attachment_entry(attachment: AttachmentData) -> EvidenceMapEntryData:
    if attachment.document is None:
        description = f"{attachment.kind.label()}, not parsed: {attachment.reason}"
        return EvidenceMapEntryData(id=attachment.id, name=attachment.name, kind=attachment.kind, parsed=False,
                                    description=description, source=attachment.source)
    return EvidenceMapEntryData(id=attachment.id, name=attachment.name, kind=attachment.kind, parsed=True,
                                description=describe(attachment.document), source=attachment.source,
                                children=[_attachment_entry(a) for a in attachment.document.attachments])


def describe(document) -> str:
    """A short description: "PDF, 4 pages", "email 'Subject' (Sender, 31.03.2026)", "Word document 'Title'",
    "Excel, 4 sheets (1 hidden) 'Title'"."""
    if isinstance(document, SpreadsheetDocumentData):
        return _describe_workbook(document)

    if document.email is not None:
        email = document.email
        details = [email.sender.name or email.sender.address] if email.sender else []
        if email.sent_at:
            details.append(datetime.fromisoformat(email.sent_at).strftime("%d.%m.%Y"))
        return f"email '{email.subject}' ({', '.join(details)})" if details else f"email '{email.subject}'"

    if document.kind == EvidenceKind.PDF:
        pages = document.page_count
        return f"PDF, {pages} page{'s' if pages != 1 else ''}"

    if document.title:
        return f"{document.kind.label()} '{document.title}'"
    return document.kind.label()


def _describe_workbook(workbook: SpreadsheetDocumentData) -> str:
    count = len(workbook.sheets)
    text = f"Excel, {count} sheet{'s' if count != 1 else ''}"
    hidden = workbook.coverage.hidden_sheets
    if hidden:
        text += f" ({hidden} hidden)"
    if workbook.title:
        text += f" '{workbook.title}'"
    return text


EvidenceMapEntryData.model_rebuild()
