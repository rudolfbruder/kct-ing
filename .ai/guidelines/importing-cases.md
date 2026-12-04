# Importing cases

There are two ways cases come into KCT. Do not mix them up:

| | Bench cases | SharePoint import |
|---|---|---|
| What | Test steps given by the business, with the desired result and reason per step | A control folder: control details + test plan (PDF), evidence |
| Code | `app/Domain/Bench/Services/case_service.py` (`kct.bench_cases`) | `services/importing/case_import_service.py` (`kct.importer`) |
| Steps come from | The business (the JSON) | The AI (interpretation) |
| Evidence folder | `KCT_BENCH_EVIDENCES_ROOT/<reference>/` (default `storage/bench/evidences/`) | `KCT_EVIDENCES_ROOT/<case>/` (default `storage/evidences/`) |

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
  changes after the case is created (`update` refuses; make a new case instead).
- At least one step; step `ref`s unique within the case.
- `desired_result`: `pass` or `fail`. `desired_verdict`: `effective`, `not_effective` or
  empty; empty means derived (any failing step = `not_effective`, see `expected_verdict`).
- `desired_evidence` and its `location` are optional free text; scoring compares file names
  only (see `cases-and-logic.md`).

## Import behaviour (`CaseService.import_json`)

- Accepts a path, JSON text or a dict.
- The whole file is validated first. One bad case means nothing is changed.
- Per case, by `reference`: not there = `created`; same content = `unchanged`; different =
  `updated` (all steps replaced). It returns one `ImportOutcome` per case.
- It never deletes cases. Do not add deleting to import; the business asked for no case
  withdrawal for now (`archive` / `restore` exist in the service only, not in the app).
- `export_json` writes the same format, so export, then import, gives the same cases.

## Evidence of a bench case

- Uploaded with `upload_evidence(reference, [UploadedFile(...)])`; the case must exist.
- Stored by `EvidenceService.store`: allowed types are in `app/Domain/Evidence/Services/units.py`
  (`EVIDENCE_SUFFIXES`); the same name replaces the file.
- `evidence_files(reference)` lists the files with size and SHA-256. Converted files (a PDF
  next to a `.docx`, `.xlsx.md`, ...) are never listed as evidence.
- Evidence files are never part of the JSON.

## SharePoint import (the other path)

- `import_folder(path)` or `import_zip(data, name)`. Layout:
  `<control>/Input/Evidence/...` and `<control>/Input/Test Plan and Control Details/...`.
- One AI call (`DocumentClassifierAgent`, `prompts/document_classification.md`) picks exactly
  one control details file and one test plan; everything else is evidence. `overrides` fixes a
  wrong pick.
- The source folder is only read (it may be OneDrive-synced: writing there uploads to
  SharePoint). Work on temporary copies.
- A ZIP is kept and sorted into `storage/imports/<case>/` with `import.json` (every decision
  and why).

## Data rules (both paths)

- Fake data only in the repository: made with `factories/` (`BenchCaseFactory`,
  `ControlFolderFactory`, ...), names ending in `_SAMPLE`. Real ING evidence is C3
  confidential and the repository is public.
- Never commit imported cases, exports (`storage/bench/exports/`), databases or documents.
  `tests/test_repository_hygiene.py` fails when one is committed.
