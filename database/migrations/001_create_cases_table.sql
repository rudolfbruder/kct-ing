-- A case: one control test, with a made-up id and a title.
-- Append only: a change adds a new row; the newest recorded_at is the current version.
CREATE TABLE IF NOT EXISTS `{dataset}.cases` (
  case_id     STRING    NOT NULL,   -- made-up id, e.g. KC-0472
  title       STRING    NOT NULL,
  recorded_at TIMESTAMP NOT NULL
)
PARTITION BY DATE(recorded_at)
CLUSTER BY case_id;
