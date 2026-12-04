"""Cases of the bench: test steps with their desired results, given by the business.

A case is the fixed "exam" a run is scored against:

    CaseInput     what is created, updated, imported and exported (the seed JSON format)
    Case          a stored case: CaseInput plus id, archived and dates

The desired results are never sent to the AI; only the reference and the description of
each step are (see app/Domain/Bench/Services/run_service.py).
"""
from __future__ import annotations

import re
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

StepResultValue = Literal["pass", "fail"]
Verdict = Literal["effective", "not_effective"]

# The reference names the case's evidence folder, so it must be a safe folder name.
REFERENCE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}")


class DesiredEvidence(BaseModel):
    """Where the business found the proof. `location` is free text (page, sheet and row, ...)."""

    file: str
    location: str = ""


class CaseStep(BaseModel):
    ref: str = Field(description='The step\'s reference, unique in the case, e.g. "01"')
    description: str
    desired_result: StepResultValue
    desired_reason: str = ""
    desired_evidence: List[DesiredEvidence] = []

    @field_validator("ref", "description")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("must not be empty")
        return value


class CaseInput(BaseModel):
    """One case as it is created, imported or exported."""

    reference: str
    title: str = ""
    control: str = ""
    # Optional: without it, the desired verdict is derived from the steps (any fail = not effective).
    desired_verdict: Optional[Verdict] = None
    desired_reason: str = ""
    steps: List[CaseStep]

    @field_validator("reference")
    @classmethod
    def _reference(cls, value: str) -> str:
        value = value.strip()
        if not REFERENCE.fullmatch(value):
            raise ValueError("use letters, digits, '-', '_' and '.' only (it names the evidence folder)")
        return value

    @model_validator(mode="after")
    def _steps(self) -> "CaseInput":
        if not self.steps:
            raise ValueError("a case needs at least one test step")
        refs = [s.ref for s in self.steps]
        double = sorted({r for r in refs if refs.count(r) > 1})
        if double:
            raise ValueError(f"step references must be unique, repeated: {', '.join(double)}")
        return self

    @property
    def expected_verdict(self) -> Verdict:
        """The desired verdict, or derived from the steps when the business gave none."""
        if self.desired_verdict:
            return self.desired_verdict
        return "not_effective" if any(s.desired_result == "fail" for s in self.steps) else "effective"

    def as_input(self) -> "CaseInput":
        return CaseInput(**self.model_dump(include=set(CaseInput.model_fields)))


class Case(CaseInput):
    id: str
    archived: bool = False
    created_at: str
    updated_at: str


class CaseFile(BaseModel):
    """The seed / export file: {"cases": [...]}."""

    cases: List[CaseInput]
