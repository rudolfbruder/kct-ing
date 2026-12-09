"""MemoryParseResultRepository: results kept in memory only (tests, and working without BigQuery)."""
from __future__ import annotations

from typing import List

from app.Domain.Evidence.Contracts.parse_result_repository import ParseResultRepository
from app.Domain.Evidence.Data.parse_result import ParseResultData


class MemoryParseResultRepository(ParseResultRepository):
    def __init__(self) -> None:
        self.results: List[ParseResultData] = []

    def save(self, result: ParseResultData) -> None:
        self.results.append(result)

    def for_case(self, case_id: str) -> List[ParseResultData]:
        return [r for r in self.results if r.case_id == case_id]
