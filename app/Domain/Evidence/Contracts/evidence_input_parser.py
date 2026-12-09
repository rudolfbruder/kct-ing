"""EvidenceInputParser: what every evidence parser offers (Laravel: an interface in Contracts/).

A parser turns one evidence file into StructuredDocumentData: one generic JSON schema for
every kind of file (docs/contracts/evidence_structure.v2.md). PdfEvidenceInputParser is the
only one for now; Word, Excel or email parsers would implement the same interface.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Tuple

from app.Domain.Evidence.Data.structured_document import ParsedEvidence


class EvidenceInputParser(ABC):
    extensions: Tuple[str, ...] = ()          # lower case, with the dot: (".pdf",)

    def supports(self, file_name: str) -> bool:
        return Path(file_name).suffix.lower() in self.extensions

    @abstractmethod
    def parse(self, data: bytes, file_name: str) -> ParsedEvidence:
        """The file's structure, and the files it refers to (pictures, attachments)."""
