"""LaunchRun: StartRun and ExecuteRun in one; waits until the run is done.

    run = kct.bench.launch_run.execute("KC-0472", label="poc-3", progress=print)
    run.result, run.score
"""
from __future__ import annotations

from app.Domain.Bench.Actions.execute_run import ExecuteRun, Progress
from app.Domain.Bench.Actions.start_run import StartRun
from app.Domain.Bench.Data.run import Run


class LaunchRun:
    def __init__(self, start: StartRun, run: ExecuteRun) -> None:
        self.start = start
        self.run = run

    def execute(self, reference: str, label: str = "", progress: Progress = None) -> Run:
        return self.run.execute(self.start.execute(reference, label).run_id, progress)
