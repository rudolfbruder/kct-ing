"""Stored runs: what the database keeps about a run while it works and after it is done.

    RunMetadata   one row per run, for lists (status, progress, verdict, score figures)
    RunPart       one evidence part sent to the AI and what it answered (for debugging prompts)
    Run           all of it: metadata, the copy of the case it was run against, parts, result, score
"""
from __future__ import annotations

from typing import Dict, List, Optional

from pydantic import BaseModel

from app.Domain.Bench.Data.run_result import Citation, RunResult, RunScore, RunStatus
from app.Domain.Bench.Data.case import Case, Verdict


class RunMetadata(BaseModel):
    run_id: str
    case_id: str
    case_reference: str
    status: RunStatus
    label: str = ""
    provider: str
    model: str
    prompt_hash: str
    created_at: str
    finished_at: Optional[str] = None
    parts_total: int = 0
    parts_done: int = 0
    parts_failed: int = 0
    verdict: Optional[Verdict] = None
    needs_review: Optional[bool] = None
    verdict_match: Optional[bool] = None
    steps_matched: Optional[int] = None
    steps_total: Optional[int] = None
    input_tokens: int = 0
    output_tokens: int = 0
    estimated_cost: Optional[float] = None
    duration_seconds: Optional[float] = None
    error: str = ""


class PartFinding(BaseModel):
    """What one evidence part shows for one step, with its citations already checked."""

    step_ref: str
    relevance: str
    summary: str = ""
    citations: List[Citation] = []


class RunPart(BaseModel):
    position: int
    file: str
    label: str
    documents: List[str] = []
    status: str = "assessed"          # assessed | failed
    error: str = ""
    findings: List[PartFinding] = []
    input_tokens: int = 0
    output_tokens: int = 0


class Run(BaseModel):
    metadata: RunMetadata
    case: Case                         # the case as it was when the run started
    prompts: Dict[str, str] = {}       # the instructions used, by agent name
    parts: List[RunPart] = []
    result: Optional[RunResult] = None
    score: Optional[RunScore] = None
