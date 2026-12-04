"""ExecuteRun: the work of one run of the AI over a bench case, scored against its desired results.

    run = kct.bench.execute_run.execute(run_id, progress=print)       Run, with .result and .score

How a run works:
  1. StartRun stored a copy of the case with the run, with the prompts used (and their hash).
  2. The case's evidence is converted and split into parts (app/Domain/Evidence/).
  3. One AI call per part (bench_findings): what this part shows for every step, with exact
     quotes. Only the step references and descriptions are sent, never the desired results.
  4. Every quote is checked against the documents sent (Services/quote_checker.py) and gets
     an ID, e.g. p2.c1.
  5. One AI call (bench_verdict) decides each step and the case, naming the citation IDs
     that prove it. It sees the checks, so it can leave out quotes that were not found.
  6. The result is scored against the case copy (Services/scoring.py) and stored.
"""
from __future__ import annotations

import hashlib
import json
import logging
import time
from typing import Callable, Dict, List, Optional

from app.Domain.Ai.Exceptions import AiError
from app.Domain.Bench.Agents.bench_agents import BenchFindingsAgent, BenchVerdictAgent
from app.Domain.Bench.Data.case import Case
from app.Domain.Bench.Data.run import PartFinding, Run, RunPart
from app.Domain.Bench.Data.run_result import CheckCounts, Citation, EvidenceFile, RunResult
from app.Domain.Bench.Queries.case_queries import CaseQueries
from app.Domain.Bench.Services.quote_checker import QuoteChecker
from app.Domain.Bench.Services.run_outcomes import no_answer_reason, outcomes
from app.Domain.Bench.Services.run_prompts import part_prompt, steps_for_prompt, verdict_prompt
from app.Domain.Bench.Services.scoring import score as score_run
from app.Domain.Storage.Contracts.bench_repository import BenchRepository
from app.Support.clock import now
from app.Support.config import settings

log = logging.getLogger("kct")

Progress = Optional[Callable[[str], None]]


class ExecuteRun:
    def __init__(self, database: BenchRepository, cases: CaseQueries) -> None:
        self.database = database
        self.cases = cases

    def execute(self, run_id: str, progress: Progress = None) -> Run:
        say = progress or (lambda message: None)
        run = self.database.find_run(run_id)
        self.database.update_run(run_id, status="running")
        started = time.monotonic()
        try:
            result, figures = self._run(run, say)
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
            log.exception("bench run %s failed", run_id)
            self.database.update_run(run_id, status="failed", error=error, finished_at=now(),
                                     duration_seconds=round(time.monotonic() - started, 1))
            say(f"❌ {error}")
            raise
        score = score_run(result, run.case)
        self.database.finish_run(
            run_id, result, score,
            status="completed", finished_at=result.finished_at, verdict=result.verdict,
            needs_review=result.needs_review, verdict_match=score.verdict_match,
            steps_matched=score.steps_matched, steps_total=score.steps_total,
            duration_seconds=round(time.monotonic() - started, 1), **figures,
        )
        say(f"✅ verdict {result.verdict or '-'} (desired {score.desired_verdict}); "
            f"{score.steps_matched}/{score.steps_total} steps as desired; "
            f"quotes: {result.checks.verified} verified, {result.checks.wrong_page} on another page, "
            f"{result.checks.not_found} not found, {result.checks.unverifiable} to check by eye")
        return self.database.find_run(run_id)

    def _run(self, run: Run, say) -> tuple:
        meta, case = run.metadata, run.case
        evidence = self.cases.evidence(case.reference)
        say(f"{case.reference}: {len(case.steps)} test steps; converting and splitting the evidence ...")
        units = evidence.units()
        parts = evidence.parts(units)
        files = []
        for unit in units:
            data = evidence.path(unit.path).read_bytes()
            files.append(EvidenceFile(file=unit.path.as_posix(), sha256=hashlib.sha256(data).hexdigest(),
                                      size=len(data), parts=sum(p.unit == str(unit.path) for p in parts)))
        self.database.update_run(meta.run_id, parts_total=len(parts))
        say(f"{len(units)} evidence file(s), {len(parts)} part(s) to read")

        steps_json = json.dumps(steps_for_prompt(case), ensure_ascii=False, indent=1)
        known = {s.ref for s in case.steps}
        records: List[RunPart] = []
        citations: Dict[str, Citation] = {}
        done = failed = 0
        input_tokens = output_tokens = 0
        for position, part in enumerate(parts, start=1):
            say(f"[{position}/{len(parts)}] {part.label} (~{part.estimated_tokens:,} tokens) ...")
            record = RunPart(position=position, file=posix(part.unit), label=part.label,
                             documents=[d.title for d in part.documents])
            try:
                response = BenchFindingsAgent().prompt(part_prompt(case, part, steps_json),
                                                       attachments=part.documents)
                checker = QuoteChecker(part.documents)
                number = 0
                for finding in response.structured.findings:
                    if finding.step_ref not in known:
                        log.warning("%s: %s named an unknown step %s", case.reference, part.label, finding.step_ref)
                        continue
                    checked = []
                    for given in finding.citations:
                        number += 1
                        check, found_page, note = checker.check(given.document, given.page, given.quote)
                        citation = Citation(
                            id=f"p{position}.c{number}", file=posix(part.unit), part=given.document,
                            page=given.page, location=given.location, quote=given.quote,
                            check=check, found_page=found_page, note=note)
                        checked.append(citation)
                        citations[citation.id] = citation
                    record.findings.append(PartFinding(step_ref=finding.step_ref, relevance=finding.relevance,
                                                       summary=finding.summary, citations=checked))
                record.input_tokens = response.usage.input_tokens
                record.output_tokens = response.usage.output_tokens
                done += 1
                relevant = sum(f.relevance != "not_relevant" for f in record.findings)
                say(f"    ✅ {relevant} relevant step(s), {number} quote(s)")
            except AiError as exc:
                record.status, record.error = "failed", f"{type(exc).__name__}: {exc}"
                failed += 1
                say(f"    ❌ {record.error}")
            input_tokens += record.input_tokens
            output_tokens += record.output_tokens
            self.database.save_run_part(meta.run_id, record)
            self.database.update_run(meta.run_id, parts_done=done, parts_failed=failed)
            records.append(record)

        say("Deciding every test step ...")
        answer, usage = self._decide(case, records)
        input_tokens += usage[0]
        output_tokens += usage[1]
        steps = outcomes(case, answer, records, citations)
        counts = CheckCounts()
        used = {c.id: c for step in steps for c in step.citations}      # a citation used by two steps counts once
        for citation in used.values():
            setattr(counts, citation.check, getattr(counts, citation.check) + 1)
        result = RunResult(
            run_id=meta.run_id, case_reference=case.reference, status="completed", started_at=meta.created_at,
            finished_at=now(), provider=meta.provider, model=meta.model, label=meta.label,
            prompt_hash=meta.prompt_hash,
            verdict=answer.verdict if answer else None,
            reason=answer.reason if answer else no_answer_reason(records),
            steps=steps, evidence=files, checks=counts,
            needs_review=answer is None or any(s.result == "no_evidence" or not s.backed for s in steps),
        )
        config = settings()
        cost = None
        if config.price_input_per_mtok or config.price_output_per_mtok:
            cost = round((input_tokens * config.price_input_per_mtok
                          + output_tokens * config.price_output_per_mtok) / 1_000_000, 4)
        return result, dict(input_tokens=input_tokens, output_tokens=output_tokens, estimated_cost=cost)

    def _decide(self, case: Case, records: List[RunPart]):
        if not any(r.status == "assessed" for r in records):
            return None, (0, 0)
        response = BenchVerdictAgent().prompt(verdict_prompt(case, records))
        return response.structured, (response.usage.input_tokens, response.usage.output_tokens)


def posix(path) -> str:
    return str(path).replace("\\", "/")
