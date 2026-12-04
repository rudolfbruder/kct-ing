"""From the AI's verdict to one StepOutcome per test step of the case."""
from __future__ import annotations

import logging
from typing import Dict, List, Optional

from app.Domain.Bench.Data.answers import BenchVerdict
from app.Domain.Bench.Data.case import Case
from app.Domain.Bench.Data.run import RunPart
from app.Domain.Bench.Data.run_result import Citation, StepOutcome

log = logging.getLogger("kct")


def outcomes(case: Case, answer: Optional[BenchVerdict], records: List[RunPart],
              citations: Dict[str, Citation]) -> List[StepOutcome]:
    given = {s.step_ref: s for s in answer.steps} if answer else {}
    outcomes = []
    for step in case.steps:
        decision = given.get(step.ref)
        if decision is None:
            reason = ("The model gave no result for this step." if answer
                      else no_answer_reason(records))
            outcomes.append(StepOutcome(ref=step.ref, result="no_evidence", reason=reason))
            continue
        chosen = [citations[i] for i in dict.fromkeys(decision.citation_ids) if i in citations]
        unknown = [i for i in decision.citation_ids if i not in citations]
        if unknown:
            log.warning("%s step %s: unknown citation IDs %s", case.reference, step.ref, unknown)
        outcomes.append(StepOutcome(ref=step.ref, result=decision.result, reason=decision.reason, citations=chosen))
    return outcomes


def no_answer_reason(records: List[RunPart]) -> str:
    if not records:
        return "No evidence files are uploaded for this case."
    return "None of the evidence could be read by the AI (see the failed parts)."
