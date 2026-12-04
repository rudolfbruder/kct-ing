"""What every bench database driver must offer (Laravel: a repository interface).

Callers depend on this contract only, so switching from memory to SQLite (or BigQuery
later) is a setting, not a change to callers.
"""
from __future__ import annotations

from typing import List, Optional, Protocol

from app.Domain.Bench.Data.run_result import RunResult, RunScore
from app.Domain.Bench.Data.case import Case
from app.Domain.Bench.Data.run import Run, RunMetadata, RunPart


class BenchRepository(Protocol):
    """Bench cases and their runs (app/Domain/Bench/). Same on every driver."""

    def save_case(self, case: "Case") -> None:
        """Insert the case, or replace it (and all its steps) when the id exists."""
        ...

    def find_case(self, reference: str) -> "Case":
        """Raises RecordNotFoundError when there is no case with this reference."""
        ...

    def cases(self, include_archived: bool = False) -> List["Case"]:
        """Every case, by reference."""
        ...

    def create_run(self, run: "Run") -> None:
        """A new run: its metadata, the copy of the case and the prompts."""
        ...

    def update_run(self, run_id: str, **fields) -> None:
        """Change metadata fields (status, parts_done, error, ...)."""
        ...

    def save_run_part(self, run_id: str, part: "RunPart") -> None:
        ...

    def finish_run(self, run_id: str, result: "RunResult", score: Optional["RunScore"], **fields) -> None:
        """Store the result and score (also as flat rows: steps, citations) and the final metadata."""
        ...

    def find_run(self, run_id: str) -> "Run":
        """Raises RecordNotFoundError when there is no such run."""
        ...

    def runs(self, case_reference: Optional[str] = None) -> List["RunMetadata"]:
        """Metadata of every run, newest first, optionally of one case."""
        ...
