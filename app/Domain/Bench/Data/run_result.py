"""What a bench run produces.

    RunResult   the answer of the AI for one case, with checked citations. This is the
                contract other applications get (later through the API), so it is versioned:
                adding a field raises the minor version (1.1), renaming or removing one the
                major version (2.0). Its JSON Schema is docs/contracts/run_result.v1.json.
    RunScore    the run compared with the case's desired results. Bench only: in production
                there are no desired results.

A citation's `check` is set by our code, never by the AI (app/Domain/Bench/Services/quote_checker.py):

    verified       the quote is on the cited page (or in the cited text)
    wrong_page     the quote is in the cited document, but on another page (found_page)
    not_found      the quote is not in the cited document, or the document was not sent
    unverifiable   nothing to check against: a picture, or a scanned page without text
"""
from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from app.Domain.Bench.Data.case import Verdict

SCHEMA_VERSION = "1.0"

Check = Literal["verified", "wrong_page", "not_found", "unverifiable"]
StepResult = Literal["pass", "fail", "no_evidence"]
RunStatus = Literal["queued", "running", "completed", "failed"]

# A citation with one of these checks shows the quote really is in the evidence.
BACKED = ("verified", "wrong_page")


class Citation(BaseModel):
    id: str = Field(description='ID within the run, e.g. "p2.c1" (2nd evidence part, 1st citation)')
    file: str = Field(description="The evidence file as uploaded, e.g. EV-07_access_review.docx")
    part: str = Field(description="The document the AI read: the file itself, its PDF, or an attachment")
    page: Optional[int] = None
    location: str = ""
    quote: str = ""
    check: Check
    found_page: Optional[int] = Field(None, description="For wrong_page: the page the quote is on")
    note: str = ""


class StepOutcome(BaseModel):
    ref: str
    result: StepResult
    reason: str
    citations: List[Citation] = []

    @property
    def backed(self) -> bool:
        """At least one citation whose quote was found in the evidence."""
        return any(c.check in BACKED for c in self.citations)


class EvidenceFile(BaseModel):
    file: str
    sha256: str
    size: int
    parts: int = Field(description="How many parts it was split into for the AI")


class CheckCounts(BaseModel):
    verified: int = 0
    wrong_page: int = 0
    not_found: int = 0
    unverifiable: int = 0


class RunResult(BaseModel):
    schema_version: str = SCHEMA_VERSION
    run_id: str
    case_reference: str
    status: RunStatus
    started_at: str
    finished_at: Optional[str] = None
    provider: str
    model: str
    label: str = Field("", description="Free name of the run, e.g. the prompt version tried")
    prompt_hash: str = Field(description="First 12 characters of the SHA-256 of the prompts used")
    verdict: Optional[Verdict] = None
    reason: str = ""
    steps: List[StepOutcome] = []
    evidence: List[EvidenceFile] = []
    checks: CheckCounts = CheckCounts()
    needs_review: bool = Field(
        False, description="True when a step has no evidence, or none of its quotes was found in the evidence")
    error: str = ""


class StepScore(BaseModel):
    ref: str
    desired_result: str
    result: Optional[str] = None
    match: bool
    desired_files: List[str] = []
    cited_files: List[str] = []
    # None when the business gave no desired evidence for the step.
    evidence_match: Optional[bool] = None


class RunScore(BaseModel):
    run_id: str
    case_reference: str
    desired_verdict: Verdict
    verdict: Optional[Verdict] = None
    verdict_match: bool
    steps_matched: int
    steps_total: int
    evidence_matched: int
    evidence_total: int
    steps: List[StepScore] = []
    case_changed: bool = Field(False, description="The case was edited after this run; scored against the run's copy")
