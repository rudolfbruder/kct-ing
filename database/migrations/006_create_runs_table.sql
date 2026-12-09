-- A run: one launch of the check for a case. It summarises the test plan and the control
-- details, checks the evidence for every test step, and is scored against the desired outcomes.
-- One row per run, written when the run ends (append only).
CREATE TABLE IF NOT EXISTS `{dataset}.runs` (
  run_id                  STRING    NOT NULL,
  case_id                 STRING    NOT NULL,
  status                  STRING    NOT NULL,   -- done | failed
  error                   STRING,               -- why it failed
  started_at              TIMESTAMP NOT NULL,
  finished_at             TIMESTAMP NOT NULL,
  duration_seconds        FLOAT64,
  provider                STRING,               -- gemini | anthropic
  model                   STRING,
  input_tokens            INT64,
  output_tokens           INT64,
  cost                    NUMERIC,
  cost_currency           STRING,
  test_plan_summary       STRING,
  control_details_summary STRING,
  steps_total             INT64,
  steps_matched           INT64,                -- actual outcome = desired outcome
  score                   FLOAT64               -- steps_matched / steps_total
)
PARTITION BY DATE(started_at)
CLUSTER BY case_id;
