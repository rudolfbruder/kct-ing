-- The test steps of a case, as given by the business (JSON or Excel).
-- Append only: an import adds all steps of the case again; the newest recorded_at wins.
CREATE TABLE IF NOT EXISTS `{dataset}.test_steps` (
  case_id         STRING    NOT NULL,
  step_ref        STRING    NOT NULL,   -- e.g. "01"
  position        INT64     NOT NULL,   -- order in the test plan
  text            STRING    NOT NULL,   -- what to check
  desired_outcome STRING,               -- pass | fail, as the business expects
  desired_reason  STRING,               -- why, when the business gives it
  recorded_at     TIMESTAMP NOT NULL
)
PARTITION BY DATE(recorded_at)
CLUSTER BY case_id;
