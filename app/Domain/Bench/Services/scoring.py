"""Scores a run against the desired results of its case.

Per step:
    match            the AI's result equals the desired result (pass / fail)
    evidence_match   the AI cites at least one of the files the business named; None when the
                     business named none. Files are compared by name without folder, extension
                     and case, so "EV-01 tickets.docx" matches a citation of "EV-01 tickets.pdf".
Per case:
    verdict_match    the AI's verdict equals the desired verdict (given, or derived from the steps)
"""
from __future__ import annotations

import re
from typing import List

from app.Domain.Bench.Data.run_result import RunResult, RunScore, StepScore
from app.Domain.Bench.Data.case import CaseInput


def _name(file: str) -> str:
    name = file.replace("\\", "/").rsplit("/", 1)[-1].lower()
    name = re.sub(r"\s*\([^()]*\)\s*$", "", name)            # "(pages 1-50 of 120)"
    for _ in range(2):                                       # x.msg.md, x.xlsx.md
        name = re.sub(r"\.[a-z0-9]{1,5}$", "", name)
    return re.sub(r"[\s_]+", " ", name).strip()


def _same_file(a: str, b: str) -> bool:
    a, b = _name(a), _name(b)
    return bool(a) and bool(b) and (a == b or a in b or b in a)


def score(result: RunResult, case: CaseInput, case_changed: bool = False) -> RunScore:
    by_ref = {s.ref: s for s in result.steps}
    steps: List[StepScore] = []
    for step in case.steps:
        outcome = by_ref.get(step.ref)
        cited = sorted({c.file for c in outcome.citations} | {c.part for c in outcome.citations}) if outcome else []
        desired_files = [e.file for e in step.desired_evidence]
        evidence_match = None
        if desired_files:
            evidence_match = any(_same_file(d, c) for d in desired_files for c in cited)
        steps.append(StepScore(
            ref=step.ref, desired_result=step.desired_result, result=outcome.result if outcome else None,
            match=bool(outcome) and outcome.result == step.desired_result,
            desired_files=desired_files, cited_files=sorted({c.file for c in outcome.citations}) if outcome else [],
            evidence_match=evidence_match,
        ))
    with_evidence = [s for s in steps if s.evidence_match is not None]
    return RunScore(
        run_id=result.run_id,
        case_reference=case.reference,
        desired_verdict=case.expected_verdict,
        verdict=result.verdict,
        verdict_match=result.verdict == case.expected_verdict,
        steps_matched=sum(s.match for s in steps),
        steps_total=len(steps),
        evidence_matched=sum(bool(s.evidence_match) for s in with_evidence),
        evidence_total=len(with_evidence),
        steps=steps,
        case_changed=case_changed,
    )
