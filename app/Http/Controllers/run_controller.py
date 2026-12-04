"""RunController: bench runs over HTTP. A run waits for the AI, so the request takes minutes."""
from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel

from app.Domain.Bench.Data.run import Run, RunMetadata
from bootstrap.app import boot


class LaunchRunRequest(BaseModel):
    label: str = ""


class RunController:
    def store(self, reference: str, request: Optional[LaunchRunRequest] = None) -> Run:
        return boot().bench.launch_run.execute(reference, label=(request.label if request else ""))

    def index(self, reference: Optional[str] = None) -> List[RunMetadata]:
        return boot().bench.runs.list(reference)

    def show(self, run_id: str) -> Run:
        return boot().bench.runs.find(run_id)
