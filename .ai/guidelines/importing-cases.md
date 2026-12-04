# Importing bench cases

Cases come from the business as JSON: test steps with the desired result and reason per step.
Code: `app/Domain/Bench/Actions/import_cases.py` (`kct.bench.import_cases`), the model in
`app/Domain/Bench/Data/case.py`. Evidence goes to `KCT_BENCH_EVIDENCES_ROOT/<reference>/`
(default `storage/bench/evidences/`).

## Bench cases: the JSON format

One format for seeding, importing, exporting and the API later: `{"cases": [...]}`, validated
by `CaseFile` / `CaseInput` in `app/Domain/Bench/Data/case.py`. Sample:
`docs/samples/bench_cases_SAMPLE.json`.

```json
{"cases": [{
  "reference": "KC-0472",
  "title": "Privileged password resets, 2026 Q1",
  "control": "CTL-IAM-0472",
  "desired_verdict": "not_effective",
  "desired_reason": "...",
  "steps": [
    {"ref": "01", "description": "What the tester checks",
     "desired_result": "fail", "desired_reason": "...",
     "desired_evidence": [{"file": "EV-01_tickets.docx", "location": "table, row SD-105112"}]}
  ]
}]}
```

Required: `reference`, `steps`, and per step `ref`, `description`, `desired_result`. Rules
the model enforces (keep them, and test any new one):

- `reference`: letters, digits, `-`, `_`, `.` only; it names the evidence folder. It never
  changes after the case is created (`UpdateCase` refuses; make a new case instead).
- At least one step; step `ref`s unique within the case.
- `desired_result`: `pass` or `fail`. `desired_verdict`: `effective`, `not_effective` or
  empty; empty means derived (any failing step = `not_effective`, see `expected_verdict`).
- `desired_evidence` and its `location` are optional free text; scoring compares file names
  only (see `cases-and-logic.md`).

## Import behaviour (`ImportCases`)

- Accepts a path, JSON text or a dict.
- The whole file is validated first. One bad case means nothing is changed.
- Per case, by `reference`: not there = `created`; same content = `unchanged`; different =
  `updated` (all steps replaced). It returns one `ImportOutcome` per case.
- It never deletes cases. Do not add deleting to import; the business asked for no case
  withdrawal for now (`ArchiveCase` exists as an action only, not in the app).
- `ExportCases` writes the same format, so export, then import, gives the same cases.
- Over HTTP: `POST /api/v1/cases/import` with the JSON body, `GET /api/v1/cases/export`.

## Evidence of a bench case

- Uploaded with `kct.bench.upload_case_evidence.execute(reference, [UploadedFile(...)])`
  (or `POST /api/v1/cases/{reference}/evidence`); the case must exist.
- Stored by `EvidenceService.store`: allowed types are in `app/Domain/Evidence/Services/units.py`
  (`EVIDENCE_SUFFIXES`); the same name replaces the file.
- `kct.bench.cases.evidence_files(reference)` lists the files with size and SHA-256. Converted files (a PDF
  next to a `.docx`, `.xlsx.md`, ...) are never listed as evidence.
- Evidence files are never part of the JSON.

## Data rules

- Fake data only in the repository: made with `factories/` (`BenchCaseFactory`, ...), names
  ending in `_SAMPLE`. Real ING evidence is C3
  confidential and the repository is public.
- Never commit imported cases, exports (`storage/bench/exports/`), databases or documents.
  `tests/Feature/test_repository_hygiene.py` fails when one is committed.
