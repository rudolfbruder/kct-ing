"""EvidenceQueries: what evidence there is to parse, what was parsed, and its output files.

    kct.evidence.queries.files("KC-0472/")          PDFs that can be parsed (outputs left out)
    kct.evidence.queries.results("KC-0472")          ParseResultData of the case, oldest first
    kct.evidence.queries.output_file(result, "images/p3_1.png")   bytes of a file of the output
"""
from __future__ import annotations

from typing import List

from app.Domain.Evidence.Actions.parse_evidence import OUTPUT_SUFFIX, output_folder
from app.Domain.Evidence.Contracts.evidence_storage import EvidenceStorage
from app.Domain.Evidence.Contracts.parse_result_repository import ParseResultRepository
from app.Domain.Evidence.Data.parse_result import ParseResultData
from app.Domain.Evidence.Services.evidence_parsers import EvidenceParsers


class EvidenceQueries:
    def __init__(self, parsers: EvidenceParsers, storage: EvidenceStorage, results: ParseResultRepository) -> None:
        self.parsers = parsers
        self.storage = storage
        self.repository = results

    def files(self, prefix: str = "") -> List[str]:
        # Only files we can parse, and not the PDFs we wrote ourselves (embedded files in *.structure/).
        return [path for path in self.storage.list(prefix)
                if self.parsers.supports(path) and f"{OUTPUT_SUFFIX}/" not in path]

    def results(self, case_id: str) -> List[ParseResultData]:
        return self.repository.for_case(case_id)

    def output_file(self, result: ParseResultData, relative: str) -> bytes:
        return self.storage.read(output_folder(result.file) + relative)
