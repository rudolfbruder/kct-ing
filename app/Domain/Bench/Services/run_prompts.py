"""The prompts of a bench run. Only the steps' references and descriptions go to the AI,
never the desired results (tests/Feature check this)."""
from __future__ import annotations

import hashlib
import json
from typing import Dict, List

from app.Domain.Bench.Data.case import Case
from app.Domain.Bench.Data.run import RunPart


def steps_for_prompt(case: Case) -> List[dict]:
    return [{"ref": s.ref, "description": s.description} for s in case.steps]


def part_prompt(case: Case, part, steps_json: str) -> str:
    documents = "\n".join(f"- {d.title}" for d in part.documents)
    heading = " - ".join(x for x in (case.reference, case.title, case.control) if x)
    return (
        f"Case: {heading}\n"
        f"Evidence: {part.label}\n"
        f"Evidence documents in this request (cite these titles exactly):\n{documents}\n\n"
        f"Test steps (JSON):\n{steps_json}\n\n"
        "Record what this evidence shows for every test step, with exact quotes."
    )


def verdict_prompt(case: Case, records: List[RunPart]) -> str:
    findings = [
        {"evidence": r.label, "status": r.status, "error": r.error,
         "findings": [
             {"step_ref": f.step_ref, "relevance": f.relevance, "summary": f.summary,
              "citations": [{"id": c.id, "document": c.part, "page": c.page, "location": c.location,
                             "quote": c.quote, "check": c.check} for c in f.citations]}
             for f in r.findings]}
        for r in records
    ]
    heading = " - ".join(x for x in (case.reference, case.title, case.control) if x)
    return (
        f"Case: {heading}\n\n"
        f"Test steps (JSON):\n{json.dumps(steps_for_prompt(case), ensure_ascii=False, indent=1)}\n\n"
        f"Findings per evidence part (JSON):\n{json.dumps(findings, ensure_ascii=False, indent=1)}\n\n"
        "Decide every test step and the case."
    )


def prompt_hash(prompts: Dict[str, str]) -> str:
    text = "\n".join(f"## {name}\n{prompts[name]}" for name in sorted(prompts))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]
