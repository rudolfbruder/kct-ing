-- The parsed evidence PDFs of a case (one row per file per parse).
-- Append only: parsing a file again adds a new row; the newest parsed_at wins.
CREATE TABLE IF NOT EXISTS `{dataset}.evidences` (
  case_id    STRING    NOT NULL,
  file       STRING    NOT NULL,   -- path in the bucket, e.g. KC-0472/EV-07.pdf
  file_uri   STRING    NOT NULL,   -- gs://bucket/KC-0472/EV-07.pdf
  output_uri STRING    NOT NULL,   -- gs://bucket/KC-0472/EV-07.structure/structure.json
  sha256     STRING    NOT NULL,   -- of the PDF
  parsed_at  TIMESTAMP NOT NULL,
  document   JSON      NOT NULL    -- kct.evidence-structure/2 (docs/contracts/evidence_structure.v2.md)
)
PARTITION BY DATE(parsed_at)
CLUSTER BY case_id;
