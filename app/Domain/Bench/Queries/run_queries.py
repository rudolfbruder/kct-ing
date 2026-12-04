"""RunQueries: read bench runs.

    kct.bench.runs.find(run_id)          Run: metadata, the case copy, parts, result, score
    kct.bench.runs.list("KC-0472")       [RunMetadata], newest first
    kct.bench.runs.result(run_id)        RunResult or None
    kct.bench.runs.score(run_id)         RunScore or None, with case_changed when the case was edited since
"""
from __future__ import annotations

from typing import List, Optional

from app.Domain.Bench.Data.run import Run, RunMetadata
from app.Domain.Bench.Data.run_result import RunResult, RunScore
from app.Domain.Bench.Queries.case_queries import CaseQueries
from app.Domain.Storage.Contracts.bench_repository import BenchRepository


class RunQueries:
    def __init__(self, database: BenchRepository, cases: CaseQueries) -> None:
        self.database = database
        self.cases = cases

    def find(self, run_id: str) -> Run:
        return self.database.find_run(run_id)

    def list(self, reference: Optional[str] = None) -> List[RunMetadata]:
        return self.database.runs(reference)

    def result(self, run_id: str) -> Optional[RunResult]:
        return self.find(run_id).result

    def score(self, run_id: str) -> Optional[RunScore]:
        run = self.find(run_id)
        if run.score is None:
            return None
        try:
            current = self.cases.find(run.case.reference).as_input()
        except Exception:
            current = None
        return run.score.model_copy(update={"case_changed": current is not None and current != run.case.as_input()})
