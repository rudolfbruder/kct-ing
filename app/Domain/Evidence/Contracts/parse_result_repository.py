"""ParseResultRepository: where every parse result is recorded (case id, file, output).

Implementations: BigQueryParseResultRepository, MemoryParseResultRepository (tests, and
working without BigQuery; nothing is kept after a restart).
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List

from app.Domain.Evidence.Data.evidence_status import ParsedFileData
from app.Domain.Evidence.Data.parse_result import ParseResultData


class ParseResultRepository(ABC):
    @abstractmethod
    def save(self, result: ParseResultData) -> None: ...

    @abstractmethod
    def for_case(self, case_id: str) -> List[ParseResultData]:
        """Every result of the case, oldest first."""

    @abstractmethod
    def parsed_files(self) -> List[ParsedFileData]:
        """The newest parse of every file, without the JSON, sorted by file."""
