-- What a run found for each test step: the actual outcome, why, and where in the evidence.
CREATE TABLE IF NOT EXISTS `{dataset}.run_step_results` (
  run_id          STRING    NOT NULL,
  case_id         STRING    NOT NULL,
  step_ref        STRING    NOT NULL,
  actual_outcome  STRING    NOT NULL,   -- pass | fail | no_evidence, as the AI found
  reason          STRING,
  citations       JSON,                 -- [{"file": "KC-0472/EV-07.pdf", "block": "p3.b2", "quote": "..."}]
  desired_outcome STRING,               -- copied from the test step at run time
  matches_desired BOOL,
  recorded_at     TIMESTAMP NOT NULL
)
PARTITION BY DATE(recorded_at)
CLUSTER BY case_id, run_id;
