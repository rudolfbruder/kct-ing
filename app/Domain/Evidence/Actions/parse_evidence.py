"""ParseEvidence: parse one evidence file of a case, save the JSON next to it, record the result.

    result = kct.evidence.parse_evidence.execute("KC-0472", "KC-0472/EV-07.pdf")
    result.document              StructuredDocumentData
    result.output_uri            gs://bucket/KC-0472/EV-07.structure/structure.json

What is written next to the file (the folder is emptied first, so nothing of an earlier run stays):

    KC-0472/EV-07.structure/structure.json
    KC-0472/EV-07.structure/images/p3_1.png              pictures, as named in the JSON
    KC-0472/EV-07.structure/attachments/1_approval.pdf   files embedded in the PDF

and one row in the results table (BigQuery): case id, file, output, the JSON.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import PurePosixPath

from app.Domain.Evidence.Contracts.evidence_storage import EvidenceStorage
from app.Domain.Evidence.Contracts.parse_result_repository import ParseResultRepository
from app.Domain.Evidence.Data.parse_result import ParseResultData
from app.Domain.Evidence.Services.evidence_parsers import EvidenceParsers

OUTPUT_SUFFIX = ".structure"
JSON_NAME = "structure.json"


def output_folder(path: str) -> str:
    """KC-0472/EV-07.pdf -> KC-0472/EV-07.structure/"""
    file = PurePosixPath(path)
    return str(file.with_name(file.stem + OUTPUT_SUFFIX)) + "/"


class ParseEvidence:
    def __init__(self, parsers: EvidenceParsers, storage: EvidenceStorage, results: ParseResultRepository) -> None:
        self.parsers = parsers
        self.storage = storage
        self.results = results

    def execute(self, case_id: str, path: str) -> ParseResultData:
        # Parse first: a file that cannot be parsed leaves the output of an earlier run untouched.
        name = PurePosixPath(path).name
        parser = self.parsers.for_file(name)
        data = self.storage.read(path)
        parsed = parser.parse(data, name)

        # Empty the output folder, so no picture of an earlier run stays next to the new JSON.
        folder = output_folder(path)
        self.storage.delete_folder(folder)
        for relative, content in sorted(parsed.assets.items()):
            self.storage.write(folder + relative, content)
        document_json = json.dumps(parsed.document.to_json(), ensure_ascii=False, indent=2) + "\n"
        self.storage.write(folder + JSON_NAME, document_json.encode("utf-8"))

        result = ParseResultData(
            case_id=case_id,
            file=path,
            file_uri=self.storage.uri(path),
            output_uri=self.storage.uri(folder + JSON_NAME),
            sha256=parsed.document.sha256,
            parsed_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            document=parsed.document,
        )
        self.results.save(result)
        return result
