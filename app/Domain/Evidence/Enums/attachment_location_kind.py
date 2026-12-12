"""AttachmentLocationKind: where in its parent an attachment was found."""
from __future__ import annotations

from enum import Enum


class AttachmentLocationKind(str, Enum):
    PDF_EMBEDDED = "pdf_embedded"            # in the PDF's list of embedded files
    EMAIL_ATTACHMENT = "email_attachment"    # attached to an email
    WORD_EMBEDDED = "word_embedded"          # an object inserted into a Word document
    WORD_LINKED = "word_linked"              # a linked object: only a path, the file is not inside
    WORD_IMPORTED = "word_imported"          # an imported part (altChunk)
    SPREADSHEET_EMBEDDED = "spreadsheet_embedded"   # an object inserted into an Excel sheet
    SPREADSHEET_LINKED = "spreadsheet_linked"       # a linked object on a sheet: only a path

    def label(self) -> str:
        return {
            AttachmentLocationKind.PDF_EMBEDDED: "embedded in",
            AttachmentLocationKind.EMAIL_ATTACHMENT: "attached to",
            AttachmentLocationKind.WORD_EMBEDDED: "embedded in",
            AttachmentLocationKind.WORD_LINKED: "linked from",
            AttachmentLocationKind.WORD_IMPORTED: "imported into",
            AttachmentLocationKind.SPREADSHEET_EMBEDDED: "embedded in",
            AttachmentLocationKind.SPREADSHEET_LINKED: "linked from",
        }[self]

    @property
    def is_link(self) -> bool:
        """Only a path is in the document; the file itself is not inside."""
        return self in (AttachmentLocationKind.WORD_LINKED, AttachmentLocationKind.SPREADSHEET_LINKED)
