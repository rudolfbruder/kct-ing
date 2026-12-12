"""DocumentSummariser: counts the summary of a parsed evidence file from its JSON.

    summary = DocumentSummariser().summarise(document, "IAM/KC-0472/EV-21.msg")
    summary.attachment_kinds        ["email", "pdf"]
    summary.image_count             1

Walks the document and its attachments once. Pictures attached as files (an email's .png
attachment) count as pictures too; icons shown for embedded files do not. Works for both
schemas: for a workbook `part_count` is its number of sheets.
"""
from __future__ import annotations

from typing import Iterator, List

from app.Domain.Evidence.Data.document_summary import DocumentSummaryData
from app.Domain.Evidence.Data.spreadsheet_document import SpreadsheetDocumentData
from app.Domain.Evidence.Data.structured_document import AttachmentData
from app.Domain.Evidence.Enums import EvidenceKind


class DocumentSummariser:
    def summarise(self, document, path: str) -> DocumentSummaryData:
        documents = [document] + [a.document for a in _all_attachments(document) if a.document is not None]
        attachments = list(_all_attachments(document))
        email = getattr(document, "email", None)

        return DocumentSummaryData(
            domain=_domain(path),
            kind=document.kind.value,
            file_name=document.file,
            size_bytes=document.size_bytes,
            title=document.title,
            sender=_person(email.sender) if email and email.sender else None,
            sent_at=email.sent_at if email else None,
            part_count=_part_count(document),
            table_count=sum(len(d.blocks("table")) for d in documents),
            image_count=sum(_pictures(d) for d in documents) + sum(a.kind == EvidenceKind.IMAGE for a in attachments),
            field_count=sum(len(d.blocks("field")) + len(getattr(d, "form_fields", [])) for d in documents),
            warning_count=sum(len(d.warnings) for d in documents),
            has_attachments=bool(attachments),
            attachment_count=len(attachments),
            attachment_kinds=sorted({a.kind.value for a in attachments}),
            not_parsed_count=sum(not a.parsed for a in attachments),
            schema=document.schema_,
        )


def _part_count(document) -> int:
    """Pages, parts of a Word document or an email, or sheets of a workbook."""
    if isinstance(document, SpreadsheetDocumentData):
        return len(document.sheets)
    return len(document.parts)


def _all_attachments(document) -> Iterator[AttachmentData]:
    """Every attachment of the document, and of its attachments, at every level."""
    for attachment in document.attachments:
        yield attachment
        if attachment.document is not None:
            yield from _all_attachments(attachment.document)


def _pictures(document) -> int:
    return sum(1 for block in document.blocks("image") if not block.icon)


def _domain(path: str) -> str:
    """The first folder of <domain>/<case>/<file>; None for a file that is not in a case."""
    parts: List[str] = path.split("/")
    return parts[0] if len(parts) >= 3 else None


def _person(person) -> str:
    if person.name and person.address:
        return f"{person.name} <{person.address}>"
    return person.name or person.address
