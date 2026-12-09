"""EvidenceStorage: where evidence files are read from and parse output is written to.

Paths are relative, with "/" between folders: "KC-0472/EV-07.pdf".
Implementations: GcsEvidenceStorage (a Google Cloud Storage bucket), LocalEvidenceStorage
(a folder; for tests and for working without the cloud).
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List


class EvidenceStorage(ABC):
    @abstractmethod
    def list(self, prefix: str = "") -> List[str]:
        """Every file under the prefix, sorted."""

    @abstractmethod
    def read(self, path: str) -> bytes:
        """The file's bytes; EvidenceNotFound when it is not there."""

    @abstractmethod
    def write(self, path: str, data: bytes) -> None: ...

    @abstractmethod
    def delete_folder(self, prefix: str) -> None:
        """Delete every file under the prefix (a folder ending in "/")."""

    @abstractmethod
    def uri(self, path: str) -> str:
        """Where the file is, for people and for the results table: gs://bucket/path or a file path."""
