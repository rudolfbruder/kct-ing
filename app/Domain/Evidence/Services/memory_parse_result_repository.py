"""MemoryParseResultRepository: results kept in memory only (tests, and working without BigQuery)."""
from __future__ import annotations

from typing import List

from app.Domain.Evidence.Contracts.parse_result_repository import ParseResultRepository
from app.Domain.Evidence.Data.evidence_status import ParsedFileData
from app.Domain.Evidence.Data.parse_result import ParseResultData

SUMMARY_FIELDS = {"kind", "title", "attachment_count", "not_parsed_count"}      # shown in the case status


class MemoryParseResultRepository(ParseResultRepository):
    def __init__(self) -> None:
        self.results: List[ParseResultData] = []

    def save(self, result: ParseResultData) -> None:
        self.results.append(result)

    def for_case(self, case_id: str) -> List[ParseResultData]:
        return [r for r in self.results if r.case_id == case_id]

    def parsed_files(self) -> List[ParsedFileData]:
        newest = {}
        for r in self.results:              # saved oldest first, so the last one of each file stays
            summary = r.summary.model_dump(include=SUMMARY_FIELDS) if r.summary else {}
            newest[r.file] = ParsedFileData(case_id=r.case_id, file=r.file, output_uri=r.output_uri,
                                            parsed_at=r.parsed_at, **summary)
        return [newest[file] for file in sorted(newest)]
