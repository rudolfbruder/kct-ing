# Interpretation (control details + test plan into test steps)

Code: `services/control_testing/`. Service: `kct.interpretations` (`InterpretationService`).

## Flow

1. `create_case(control_details, test_plan)`: stores the PDFs under
   `uploads/<case>/control_details/` and `uploads/<case>/test_plan/` (`FileService`); case IDs
   are `case-001`, ... (an empty `.case` file reserves the number).
2. `generate(case)`: three agents
   - `ControlDetailsSummaryAgent` (`prompts/control_details_summary.md`), text;
   - `TestPlanSummaryAgent` (`prompts/test_plan_summary.md`), text;
   - `TestStepsAgent` (`prompts/test_steps.md`), `TestStepList`.
3. Saved as one case interpretation (a run) with its test steps, in one transaction
   (`create_interpretation`), plus readable copies in `outputs/<case>/`.

An AI error becomes `InterpretationFailedError`; nothing half is saved.

## Data (`data.py`)

- `TestStepDraft`: `reference` (the step ID from the test plan, e.g. `0472-01`, or
  `DERIVED-01` for gaps the agent filled), `title`, `description`, `acceptance_criteria`
  (all must hold), `refusal_criteria` (any one fails the step).
- `TestStep`: the stored step with UUID and `status` (`pending`, then the assessment's verdict).
- Every interpretation is kept; `latest(case)` is the newest. Never overwrite one.

## Relation to the bench

The bench does not use the interpretation: its steps come from the business, with only
`ref` and `description` (see `cases-and-logic.md`). Do not mix the two models.
