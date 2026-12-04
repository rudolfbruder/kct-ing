"""ArchiveCase: hide a case from the list (its runs stay), or bring it back.

    kct.bench.archive_case.execute("KC-0472")                   archive
    kct.bench.archive_case.execute("KC-0472", archived=False)   restore
"""
from __future__ import annotations

from app.Domain.Bench.Data.case import Case
from app.Domain.Bench.Queries.case_queries import CaseQueries
from app.Domain.Storage.Contracts.bench_repository import BenchRepository
from app.Support.clock import now


class ArchiveCase:
    def __init__(self, database: BenchRepository, cases: CaseQueries) -> None:
        self.database = database
        self.cases = cases

    def execute(self, reference: str, archived: bool = True) -> Case:
        case = self.cases.find(reference)
        self.database.save_case(case.model_copy(update={"archived": archived, "updated_at": now()}))
        return self.cases.find(reference)
