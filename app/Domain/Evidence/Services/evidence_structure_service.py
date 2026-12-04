"""EvidenceStructureService: evidence files into structured JSON, before the effectiveness check.

    service = boot().structures
    result = service.parse(pdf_bytes, "EV-07.pdf")    StructureResult: .document (dict), .assets
    json_path = service.extract(Path("EV-07.pdf"))    writes the JSON and its pictures and files:

        <root>/EV-07/structure.json
        <root>/EV-07/images/p3_1.png                   pictures, as named in the JSON
        <root>/EV-07/attachments/1_approval.pdf        files embedded in the PDF (and their pictures)

    service.load(json_path)                           the JSON again, as a dict

<root> is <storage>/structure unless another folder is given. The JSON format is described in
docs/contracts/evidence_structure.v1.md. Paths in the JSON are relative to structure.json.

Only PDF is parsed in this version; other files raise UnsupportedEvidence. The same file
always gives the same JSON (no dates, no random numbers), so two runs can be compared.
"""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import List, Optional

from app.Domain.Evidence.Parsers.Pdf.pdf_structure import PdfStructure, StructureResult

PARSERS = {".pdf": PdfStructure}


class UnsupportedEvidence(ValueError):
    pass


def folder_name(file_name: str) -> str:
    stem = Path(file_name).stem
    return re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("._") or "evidence"


class EvidenceStructureService:
    def __init__(self, root: Path) -> None:
        self.root = Path(root)

    @staticmethod
    def supported(file_name: str) -> bool:
        return Path(file_name).suffix.lower() in PARSERS

    def parse(self, data: bytes, file_name: str) -> StructureResult:
        parser = PARSERS.get(Path(file_name).suffix.lower())
        if parser is None:
            raise UnsupportedEvidence(f"{file_name}: only PDF files can be parsed for now")
        return parser().parse(data, Path(file_name).name)

    def extract(self, path: Path, target: Optional[Path] = None) -> Path:
        """Parse a file and write structure.json with its pictures and files; returns the JSON path."""
        path = Path(path)
        return self.write(self.parse(path.read_bytes(), path.name), path.name, target)

    def write(self, result: StructureResult, file_name: str, target: Optional[Path] = None) -> Path:
        folder = Path(target) if target else self.root / folder_name(file_name)
        if folder.exists():
            shutil.rmtree(folder)              # nothing from an earlier run may stay behind
        folder.mkdir(parents=True)
        for relative, data in sorted(result.assets.items()):
            asset = folder / relative
            asset.parent.mkdir(parents=True, exist_ok=True)
            asset.write_bytes(data)
        json_path = folder / "structure.json"
        json_path.write_text(json.dumps(result.document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return json_path

    @staticmethod
    def load(json_path: Path) -> dict:
        return json.loads(Path(json_path).read_text(encoding="utf-8"))

    def outputs(self) -> List[Path]:
        """Every structure.json under the root, sorted."""
        if not self.root.exists():
            return []
        return sorted(self.root.glob("*/structure.json"))
