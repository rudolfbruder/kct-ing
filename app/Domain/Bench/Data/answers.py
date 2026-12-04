"""What the bench agents answer (JSON schemas sent to the model)."""
from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from app.Domain.Bench.Data.case import Verdict

Relevance = Literal["supports", "contradicts", "partly", "not_relevant"]


class FoundCitation(BaseModel):
    document: str = Field(description="Exact title of the evidence document, as listed in the prompt")
    page: Optional[int] = Field(None, description="Page number for a PDF (the real page number); empty otherwise")
    location: str = Field("", description='Where else, e.g. "Sheet \\"Users\\" row 14, column K", "email body"')
    quote: str = Field(description="A short exact quote copied from the evidence, character for character")


class StepFindingAnswer(BaseModel):
    step_ref: str = Field(description="The test step's reference, exactly as given")
    relevance: Relevance
    summary: str = Field("", description="One or two sentences on what this evidence shows for the step")
    citations: List[FoundCitation] = []


class BenchFindings(BaseModel):
    """Answer of the findings agent for one evidence part."""

    findings: List[StepFindingAnswer]


class StepDecision(BaseModel):
    step_ref: str
    result: Literal["pass", "fail", "no_evidence"]
    reason: str = Field(description="Short reason, naming the items and values that decide it")
    citation_ids: List[str] = Field([], description="IDs of the citations that prove the result, e.g. p1.c2")


class BenchVerdict(BaseModel):
    """Answer of the verdict agent: one result per step and the verdict of the case."""

    verdict: Verdict
    reason: str
    steps: List[StepDecision]
