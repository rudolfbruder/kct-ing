"""UpdateCase: replace everything of a case but its reference (title, control, steps, desired results).

    kct.bench.update_case.execute("KC-0472", {...})

Every run keeps a copy of the case as it was, so editing never changes earlier scores.
"""
from __future__ import annotations

from app.Domain.Bench.Actions.create_case import CaseLike, case_input
from app.Domain.Bench.Data.case import Case
from app.Domain.Bench.Queries.case_queries import CaseQueries
from app.Domain.Storage.Contracts.bench_repository import BenchRepository
from app.Support.clock import now


class UpdateCase:
    def __init__(self, database: BenchRepository, cases: CaseQueries) -> None:
        self.database = database
        self.cases = cases

    def execute(self, reference: str, data: CaseLike) -> Case:
        current = self.cases.find(reference)
        given = case_input(data)
        if given.reference != reference:
            raise ValueError(f"The reference cannot change ({reference} -> {given.reference}); create a new case")
        case = Case(**given.model_dump(), id=current.id, archived=current.archived,
                    created_at=current.created_at, updated_at=now())
        self.database.save_case(case)
        return self.cases.find(reference)
