"""ParseEvidence: parse one evidence file of a case, save the JSON next to it, record the result.

    result = kct.evidence.parse_evidence.execute("KC-0472", "IAM/KC-0472/EV-14.docx")
    result.document              StructuredDocumentData, with the parsed attachments inside
    result.output_uri            gs://bucket/IAM/KC-0472/EV-14.structure/structure.json

What is written next to the file (the folder is emptied first, so nothing of an earlier run stays):

    IAM/KC-0472/EV-14.structure/structure.json
    IAM/KC-0472/EV-14.structure/images/body_1.png               pictures, as named in the JSON
    IAM/KC-0472/EV-14.structure/attachments/a1_approval.msg     files found inside, at every level
    IAM/KC-0472/EV-14.structure/attachments/a1/images/...       pictures of the attachment a1

and one row in the results table (BigQuery): case id, file, output, the JSON, and a summary
(kind, title, counts of pictures and attachments, ...) as columns people can query.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import PurePosixPath

from app.Domain.Evidence.Contracts.evidence_storage import EvidenceStorage
from app.Domain.Evidence.Contracts.file_type_detector import FileTypeDetector
from app.Domain.Evidence.Contracts.parse_result_repository import ParseResultRepository
from app.Domain.Evidence.Data.parse_result import ParseResultData
from app.Domain.Evidence.Exceptions import UnsupportedEvidence
from app.Domain.Evidence.Services.attachment_resolver import AttachmentResolver
from app.Domain.Evidence.Services.document_summariser import DocumentSummariser
from app.Domain.Evidence.Services.evidence_parsers import EvidenceParsers

OUTPUT_SUFFIX = ".structure"
JSON_NAME = "structure.json"


def output_folder(path: str) -> str:
    """KC-0472/EV-07.pdf -> KC-0472/EV-07.structure/"""
    file = PurePosixPath(path)
    return str(file.with_name(file.stem + OUTPUT_SUFFIX)) + "/"


class ParseEvidence:
    def __init__(self, parsers: EvidenceParsers, detector: FileTypeDetector, attachments: AttachmentResolver,
                 summariser: DocumentSummariser, storage: EvidenceStorage, results: ParseResultRepository) -> None:
        self.parsers = parsers
        self.detector = detector
        self.attachments = attachments
        self.summariser = summariser
        self.storage = storage
        self.results = results

    def execute(self, case_id: str, path: str) -> ParseResultData:
        name = PurePosixPath(path).name
        if not self.parsers.supports(name):
            raise UnsupportedEvidence(f"{name}: no parser for this kind of file yet "
                                      f"(parsed: {', '.join(self.parsers.extensions())})")

        # Parse first: a file that cannot be parsed leaves the output of an earlier run untouched.
        # The content decides the parser, so a PDF saved as .docx is still read as a PDF.
        data = self.storage.read(path)
        parser = self.parsers.for_kind(self.detector.detect(data, name), name)
        parsed = self.attachments.resolve(parser.parse(data, name))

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
            summary=self.summariser.summarise(parsed.document, path),
        )
        self.results.save(result)
        return result
