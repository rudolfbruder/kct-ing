"""Bench storage for the memory driver: kept in the process, gone after a restart."""
from __future__ import annotations

import threading
from typing import Dict, List, Optional

from app.Domain.Bench.Data.run_result import RunResult, RunScore
from app.Domain.Bench.Data.case import Case
from app.Domain.Bench.Data.run import Run, RunMetadata, RunPart
from app.Domain.Storage.Exceptions import RecordNotFoundError


class MemoryBenchRepository:
    def __init__(self) -> None:
        self._cases: Dict[str, Case] = {}      # by id
        self._runs: Dict[str, Run] = {}
        self._lock = threading.Lock()

    # --- cases -----------------------------------------------------------------------

    def save_case(self, case: Case) -> None:
        with self._lock:
            other = next((c for c in self._cases.values() if c.reference == case.reference and c.id != case.id), None)
            if other is not None:
                raise ValueError(f"Another case already has the reference {case.reference}")
            self._cases[case.id] = case.model_copy(deep=True)

    def find_case(self, reference: str) -> Case:
        for case in self._cases.values():
            if case.reference == reference:
                return case.model_copy(deep=True)
        raise RecordNotFoundError(f"No bench case {reference}")

    def cases(self, include_archived: bool = False) -> List[Case]:
        items = [c for c in self._cases.values() if include_archived or not c.archived]
        return [c.model_copy(deep=True) for c in sorted(items, key=lambda c: c.reference)]

    # --- runs ------------------------------------------------------------------------

    def create_run(self, run: Run) -> None:
        with self._lock:
            self._runs[run.metadata.run_id] = run.model_copy(deep=True)

    def update_run(self, run_id: str, **fields) -> None:
        run = self._get(run_id)
        with self._lock:
            run.metadata = run.metadata.model_copy(update=fields)

    def save_run_part(self, run_id: str, part: RunPart) -> None:
        run = self._get(run_id)
        with self._lock:
            run.parts.append(part.model_copy(deep=True))

    def finish_run(self, run_id: str, result: RunResult, score: Optional[RunScore], **fields) -> None:
        run = self._get(run_id)
        with self._lock:
            run.result = result.model_copy(deep=True)
            run.score = score.model_copy(deep=True) if score else None
            run.metadata = run.metadata.model_copy(update=fields)

    def find_run(self, run_id: str) -> Run:
        return self._get(run_id).model_copy(deep=True)

    def runs(self, case_reference: Optional[str] = None) -> List[RunMetadata]:
        items = [r.metadata for r in self._runs.values()
                 if case_reference is None or r.metadata.case_reference == case_reference]
        return [m.model_copy() for m in sorted(items, key=lambda m: m.created_at, reverse=True)]

    def _get(self, run_id: str) -> Run:
        run = self._runs.get(run_id)
        if run is None:
            raise RecordNotFoundError(f"No bench run {run_id}")
        return run
