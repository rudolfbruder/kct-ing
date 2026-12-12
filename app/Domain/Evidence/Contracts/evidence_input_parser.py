"""EvidenceInputParser: what every evidence parser offers (Laravel: an interface in Contracts/).

A parser turns one evidence file into StructuredDocumentData: one generic JSON schema for
PDF, Word and email (docs/contracts/evidence_structure.v3.md). It does not parse the files
it finds inside the document: it returns them as `found`, and ParseEvidence sends each one to
the parser of its own kind.

    parsed = parser.parse(data, "EV-07.pdf")
    parsed = parser.parse(data, "approval.msg", folder="attachments/a1/")   # files go under folder
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Tuple

from app.Domain.Evidence.Data.structured_document import ParsedEvidenceData
from app.Domain.Evidence.Enums import EvidenceKind


class EvidenceInputParser(ABC):
    kind: EvidenceKind                        # the kind of file this parser reads
    extensions: Tuple[str, ...] = ()          # lower case, with the dot: (".pdf",)

    def supports(self, file_name: str) -> bool:
        return Path(file_name).suffix.lower() in self.extensions

    @abstractmethod
    def parse(self, data: bytes, file_name: str, folder: str = "") -> ParsedEvidenceData:
        """The file's structure, the files it refers to (pictures) and the files found inside it.

        Every path in the result starts with `folder`, so documents parsed into one output
        folder never overwrite each other's pictures.
        """
