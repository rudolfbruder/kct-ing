"""ExportCases: cases in the import format, for sharing or seeding.

    kct.bench.export_cases.execute()                    every case (not archived)
    kct.bench.export_cases.execute(["KC-0472"])
"""
from __future__ import annotations

from typing import List, Optional

from app.Domain.Bench.Data.case import CaseFile
from app.Domain.Bench.Queries.case_queries import CaseQueries


class ExportCases:
    def __init__(self, cases: CaseQueries) -> None:
        self.cases = cases

    def execute(self, references: Optional[List[str]] = None, include_archived: bool = False) -> dict:
        cases = [self.cases.find(r) for r in references] if references else self.cases.list(include_archived)
        return CaseFile(cases=[c.as_input() for c in cases]).model_dump(mode="json")
