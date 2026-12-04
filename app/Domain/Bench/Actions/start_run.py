"""StartRun: create a queued run of a case (a copy of the case and the prompts are stored with it).

    meta = kct.bench.start_run.execute("KC-0472", label="poc-3")     RunMetadata
    kct.bench.execute_run.execute(meta.run_id)                      then do the work (the API: in the background)
"""
from __future__ import annotations

import uuid

from app.Domain.Bench.Agents.bench_agents import BenchFindingsAgent, BenchVerdictAgent
from app.Domain.Bench.Data.run import Run, RunMetadata
from app.Domain.Bench.Queries.case_queries import CaseQueries
from app.Domain.Bench.Services.run_prompts import prompt_hash
from app.Domain.Storage.Contracts.bench_repository import BenchRepository
from app.Support.clock import now
from app.Support.config import settings


class StartRun:
    def __init__(self, database: BenchRepository, cases: CaseQueries) -> None:
        self.database = database
        self.cases = cases

    def execute(self, reference: str, label: str = "") -> RunMetadata:
        case = self.cases.find(reference)
        config = settings()
        prompts = {agent.name: agent().instructions() for agent in (BenchFindingsAgent, BenchVerdictAgent)}
        metadata = RunMetadata(
            run_id=str(uuid.uuid4()), case_id=case.id, case_reference=case.reference, status="queued",
            label=label, provider=config.ai_provider, model=config.ai_model,
            prompt_hash=prompt_hash(prompts), created_at=now(),
        )
        self.database.create_run(Run(metadata=metadata, case=case, prompts=prompts))
        return metadata
