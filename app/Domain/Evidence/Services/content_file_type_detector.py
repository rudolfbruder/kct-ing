"""ContentFileTypeDetector: the kind of a file from its first bytes and, for containers, what is inside.

    ContentFileTypeDetector().detect(data, "scan.pdf")      EvidenceKind.PDF, even when the name says .docx

Evidence often has wrong or missing extensions (an attachment called "document", a PDF saved
as .dat). So the content is checked first:
    %PDF                            a PDF
    a ZIP with [Content_Types].xml  an Office file: word/ = Word, xl/ = Excel, ppt/ = PowerPoint
    an OLE compound file            an Outlook .msg, an old Office file, or a password-protected Office file
    picture signatures              found by the `filetype` package
    internet mail headers           an .eml
Only when none of these match does the extension decide.
"""
from __future__ import annotations

import io
import zipfile
from pathlib import Path

import filetype
import olefile

from app.Domain.Evidence.Contracts.file_type_detector import FileTypeDetector
from app.Domain.Evidence.Enums import EvidenceKind

OLE_SIGNATURE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
EMAIL_HEADERS = (b"received:", b"from:", b"return-path:", b"mime-version:", b"message-id:", b"subject:",
                 b"date:", b"to:", b"delivered-to:", b"x-")

EXTENSIONS = {
    ".pdf": EvidenceKind.PDF, ".docx": EvidenceKind.WORD, ".docm": EvidenceKind.WORD,
    ".msg": EvidenceKind.EMAIL, ".eml": EvidenceKind.EMAIL,
    ".xlsx": EvidenceKind.SPREADSHEET, ".xlsm": EvidenceKind.SPREADSHEET, ".pptx": EvidenceKind.PRESENTATION,
    ".doc": EvidenceKind.OLD_OFFICE, ".xls": EvidenceKind.OLD_OFFICE, ".ppt": EvidenceKind.OLD_OFFICE,
    ".zip": EvidenceKind.ARCHIVE, ".7z": EvidenceKind.ARCHIVE,
    ".txt": EvidenceKind.TEXT, ".csv": EvidenceKind.TEXT, ".log": EvidenceKind.TEXT,
    ".emf": EvidenceKind.IMAGE, ".wmf": EvidenceKind.IMAGE,
}


class ContentFileTypeDetector(FileTypeDetector):
    def detect(self, data: bytes, file_name: str) -> EvidenceKind:
        if data.startswith(b"%PDF"):
            return EvidenceKind.PDF
        if data.startswith(b"PK\x03\x04"):
            return self._zip(data)
        if data.startswith(OLE_SIGNATURE):
            return self._ole(data)
        if filetype.is_image(data):
            return EvidenceKind.IMAGE
        if self._looks_like_email(data):
            return EvidenceKind.EMAIL
        return EXTENSIONS.get(Path(file_name).suffix.lower(), EvidenceKind.OTHER)

    @staticmethod
    def _zip(data: bytes) -> EvidenceKind:
        # Office files are ZIPs; the folders inside say which program made them.
        try:
            names = zipfile.ZipFile(io.BytesIO(data)).namelist()
        except zipfile.BadZipFile:
            return EvidenceKind.ARCHIVE
        if "[Content_Types].xml" not in names:
            return EvidenceKind.ARCHIVE
        if any(name.startswith("word/") for name in names):
            return EvidenceKind.WORD
        if any(name.startswith("xl/") for name in names):
            return EvidenceKind.SPREADSHEET
        if any(name.startswith("ppt/") for name in names):
            return EvidenceKind.PRESENTATION
        return EvidenceKind.ARCHIVE

    @staticmethod
    def _ole(data: bytes) -> EvidenceKind:
        # An OLE compound file is a little file system; the names of its streams tell what it holds.
        try:
            with olefile.OleFileIO(io.BytesIO(data)) as ole:
                names = {"/".join(entry) for entry in ole.listdir(streams=True, storages=True)}
        except Exception:
            return EvidenceKind.OTHER
        if "__properties_version1.0" in names or any(name.startswith("__substg1.0_") for name in names):
            return EvidenceKind.EMAIL
        if "EncryptedPackage" in names:
            return EvidenceKind.ENCRYPTED                  # a .docx/.xlsx saved with a password
        if names & {"WordDocument", "Workbook", "Book", "PowerPoint Document"}:
            return EvidenceKind.OLD_OFFICE
        return EvidenceKind.OTHER

    @staticmethod
    def _looks_like_email(data: bytes) -> bool:
        # An .eml starts with header lines such as "From: ..." or "Received: ...".
        first_line = data[:200].lstrip().split(b"\n", 1)[0].lower()
        return first_line.startswith(EMAIL_HEADERS) and b":" in first_line
