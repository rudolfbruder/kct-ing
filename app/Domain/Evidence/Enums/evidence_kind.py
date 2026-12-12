"""EvidenceKind: what kind of file a piece of evidence is, found from its content."""
from __future__ import annotations

from enum import Enum


class EvidenceKind(str, Enum):
    PDF = "pdf"
    WORD = "word"                      # .docx
    EMAIL = "email"                    # .msg or .eml
    SPREADSHEET = "spreadsheet"        # .xlsx, .xlsm (its own schema: kct.spreadsheet-structure/1)
    PRESENTATION = "presentation"      # .pptx
    IMAGE = "image"                    # png, jpg, gif, bmp, tiff, emf, ...
    OLD_OFFICE = "old_office"          # Word 97 .doc, Excel 97 .xls, PowerPoint 97 .ppt
    ENCRYPTED = "encrypted"            # an Office file protected with a password
    ARCHIVE = "archive"                # .zip and similar
    TEXT = "text"                      # plain text, .txt, .csv
    OTHER = "other"

    def label(self) -> str:
        return {
            EvidenceKind.PDF: "PDF",
            EvidenceKind.WORD: "Word document",
            EvidenceKind.EMAIL: "email",
            EvidenceKind.SPREADSHEET: "Excel workbook",
            EvidenceKind.PRESENTATION: "PowerPoint presentation",
            EvidenceKind.IMAGE: "picture",
            EvidenceKind.OLD_OFFICE: "old Office file",
            EvidenceKind.ENCRYPTED: "password-protected Office file",
            EvidenceKind.ARCHIVE: "archive",
            EvidenceKind.TEXT: "text file",
            EvidenceKind.OTHER: "file",
        }[self]
