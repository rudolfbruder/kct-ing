"""ParseEvidence: an evidence file into StructuredDocumentData, saved with its pictures and files.

    document = kct.evidence.parse_evidence.execute(Path("EV-07.pdf"))
    document = kct.evidence.parse_evidence.execute(UploadedFile("EV-07.pdf", data))
    document.sections["2_access_list"].blocks[0].rows
    kct.evidence.parsed.json_path("EV-07.pdf")              where it was saved

What is written (the folder is emptied first, so nothing of an earlier run stays):

    <storage>/structure/EV-07/structure.json
    <storage>/structure/EV-07/images/p3_1.png                 pictures, as named in the JSON
    <storage>/structure/EV-07/attachments/1_approval.pdf      files embedded in the PDF

save=False only parses. target= writes to another folder. No AI: the same file always gives
the same JSON. Files no parser reads raise UnsupportedEvidence.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Optional, Union

from app.Domain.Evidence.Data.structured_document import ParsedEvidence, StructuredDocumentData
from app.Domain.Evidence.Data.uploaded_file import UploadedFile
from app.Domain.Evidence.Queries.parsed_evidence_queries import JSON_NAME, ParsedEvidenceQueries
from app.Domain.Evidence.Services.evidence_parsers import EvidenceParsers


class ParseEvidence:
    def __init__(self, parsers: EvidenceParsers, parsed: ParsedEvidenceQueries) -> None:
        self.parsers = parsers
        self.parsed = parsed

    def execute(self, source: Union[Path, str, UploadedFile], save: bool = True,
                target: Optional[Path] = None) -> StructuredDocumentData:
        if isinstance(source, UploadedFile):
            name, data = source.name, source.data
        else:
            name, data = Path(source).name, Path(source).read_bytes()
        result = self.parsers.for_file(name).parse(data, name)
        if save:
            self._write(result, Path(target) if target else self.parsed.folder_for(name))
        return result.document

    @staticmethod
    def _write(result: ParsedEvidence, folder: Path) -> Path:
        if folder.exists():
            shutil.rmtree(folder)
        folder.mkdir(parents=True)
        for relative, data in sorted(result.assets.items()):
            asset = folder / relative
            asset.parent.mkdir(parents=True, exist_ok=True)
            asset.write_bytes(data)
        path = folder / JSON_NAME
        path.write_text(json.dumps(result.document.to_json(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return path
