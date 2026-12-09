"""LocalEvidenceStorage: evidence in a folder on this machine (tests, and working without the cloud)."""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import List

from app.Domain.Evidence.Contracts.evidence_storage import EvidenceStorage
from app.Domain.Evidence.Exceptions import EvidenceNotFound


class LocalEvidenceStorage(EvidenceStorage):
    def __init__(self, root: Path) -> None:
        self.root = Path(root)

    def _path(self, path: str) -> Path:
        full = (self.root / path).resolve()
        if not full.is_relative_to(self.root.resolve()):
            raise EvidenceNotFound(f"{path} is outside the evidence folder")
        return full

    def list(self, prefix: str = "") -> List[str]:
        if not self.root.exists():
            return []
        names = (p.relative_to(self.root).as_posix() for p in self.root.rglob("*") if p.is_file())
        return sorted(n for n in names if n.startswith(prefix))

    def read(self, path: str) -> bytes:
        full = self._path(path)
        if not full.is_file():
            raise EvidenceNotFound(f"{full} does not exist")
        return full.read_bytes()

    def write(self, path: str, data: bytes) -> None:
        full = self._path(path)
        full.parent.mkdir(parents=True, exist_ok=True)
        full.write_bytes(data)

    def delete_folder(self, prefix: str) -> None:
        folder = self._path(prefix)
        if not folder.is_dir():
            return
        shutil.rmtree(folder)

    def uri(self, path: str) -> str:
        return str(self._path(path))
