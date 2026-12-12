"""FileTypeDetector: what kind of evidence a file is, from its bytes (Laravel: an interface in Contracts/)."""
from __future__ import annotations

from abc import ABC, abstractmethod

from app.Domain.Evidence.Enums import EvidenceKind


class FileTypeDetector(ABC):
    @abstractmethod
    def detect(self, data: bytes, file_name: str) -> EvidenceKind:
        """The kind of the file. The content decides; the name is only used when the content says nothing."""
