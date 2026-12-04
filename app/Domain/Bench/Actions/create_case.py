"""CreateCase: a new bench case with its test steps and desired results.

    kct.bench.create_case.execute({"reference": "KC-0472", "steps": [...]})     CaseInput or dict
"""
from __future__ import annotations

import uuid
from typing import Union

from app.Domain.Bench.Data.case import Case, CaseInput
from app.Domain.Bench.Exceptions import CaseExistsError
from app.Domain.Bench.Queries.case_queries import CaseQueries
from app.Domain.Storage.Contracts.bench_repository import BenchRepository
from app.Support.clock import now

CaseLike = Union[CaseInput, dict]


def case_input(data: CaseLike) -> CaseInput:
    return data.as_input() if isinstance(data, CaseInput) else CaseInput.model_validate(data)


class CreateCase:
    def __init__(self, database: BenchRepository, cases: CaseQueries) -> None:
        self.database = database
        self.cases = cases

    def execute(self, data: CaseLike) -> Case:
        given = case_input(data)
        if self.cases.exists(given.reference):
            raise CaseExistsError(f"A case {given.reference} already exists; update it instead")
        stamp = now()
        case = Case(**given.model_dump(), id=str(uuid.uuid4()), created_at=stamp, updated_at=stamp)
        self.database.save_case(case)
        return self.cases.find(case.reference)
