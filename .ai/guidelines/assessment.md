# Assessment (verdicts per test step, with the report)

Code: `services/assessment/`. Service: `kct.assessments` (`AssessmentService`).

## Flow

```python
meta = kct.assessments.start(case, case_interpretation_id=None)   # queued; newest interpretation by default
kct.assessments.run(meta.assessment_id, progress=print)           # the work
kct.assessments.assess(case)                                       # both in one
```

1. The case's evidence is converted and split (`EvidenceService.units()`, `parts()`); every
   file's SHA-256 is kept.
2. One call per part: `EvidenceAssessmentAgent` (`prompts/evidence_assessment.md`, answer
   `EvidenceFindings`): per step relevance, each acceptance/refusal criterion `met` /
   `not_met` / `not_shown`, exceptions (failing items), references. The control details and
   test plan go along for context.
3. References are checked (`references.py`, `ReferenceChecker`): document sent, page inside
   the part, Excel row present. Problems are stored with the finding, never dropped.
4. One call: `VerdictAgent` (`prompts/evidence_verdict.md`, `VerdictList`): `effective` /
   `not_effective` per step, `no_evidence`, reason, exceptions, references.
5. A step without an answer gets a fallback verdict (`not_effective`, marked `fallback`).
6. The read-only PDF report (`report.py`): executive summary, traceability matrix
   (`matrix.py`), per step, evidence with SHA-256, appendix. Stored with its own SHA-256.

The API runs it in the background (`AssessmentsController.store`, FastAPI
`BackgroundTasks`); progress is in the stored metadata (`parts_done`, `parts_total`).

## Rules

- Never decide a verdict in Python from text; the model decides, the code checks references
  and records problems.
- Parts that fail are stored as failed; the run goes on and the verdict prompt is told.
- Report and dashboard use the brand from `app/Support/branding.py` (ING orange `#FF6200`, navy
  `#000066`). The logo file is never committed (`branding/logo.png`, trademark).
- The report PDF is "no changes" protected but not tamper-proof; the stored SHA-256 is the
  proof.
