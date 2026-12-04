"""ParsedEvidenceQueries: where parsed evidence is saved, and reading it back.

    kct.evidence.parsed.folder_for("EV-07.pdf")      <root>/EV-07/
    kct.evidence.parsed.json_path("EV-07.pdf")       <root>/EV-07/structure.json
    kct.evidence.parsed.load(json_path)              StructuredDocumentData
    kct.evidence.parsed.list()                       every structure.json under the root

<root> is <storage>/structure. Paths inside the JSON are relative to structure.json.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import List

from app.Domain.Evidence.Data.structured_document import StructuredDocumentData

JSON_NAME = "structure.json"


class ParsedEvidenceQueries:
    def __init__(self, root: Path) -> None:
        self.root = Path(root)

    def folder_for(self, file_name: str) -> Path:
        stem = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(file_name).stem).strip("._") or "evidence"
        return self.root / stem

    def json_path(self, file_name: str) -> Path:
        return self.folder_for(file_name) / JSON_NAME

    @staticmethod
    def load(json_path: Path) -> StructuredDocumentData:
        return StructuredDocumentData.model_validate(json.loads(Path(json_path).read_text(encoding="utf-8")))

    def list(self) -> List[Path]:
        return sorted(self.root.glob(f"*/{JSON_NAME}")) if self.root.exists() else []
