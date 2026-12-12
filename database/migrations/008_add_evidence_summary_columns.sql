-- A summary of each parsed evidence file, counted by code from the JSON, so people and queries
-- can read it without opening the JSON (BigQuery charges by the columns read; `document` is big).
-- The counts cover the file and every file inside it, at every level; part_count only the file.
-- Rows written before this migration keep these columns empty (NULL) until parsed again.
ALTER TABLE `{dataset}.evidences`
  ADD COLUMN IF NOT EXISTS domain           STRING,          -- IAM for IAM/KC-0472/EV-07.pdf
  ADD COLUMN IF NOT EXISTS kind             STRING,          -- pdf | word | email
  ADD COLUMN IF NOT EXISTS file_name        STRING,
  ADD COLUMN IF NOT EXISTS size_bytes       INT64,
  ADD COLUMN IF NOT EXISTS title            STRING,          -- email subject, document title or first heading
  ADD COLUMN IF NOT EXISTS sender           STRING,          -- emails: "Name <address>"
  ADD COLUMN IF NOT EXISTS sent_at          TIMESTAMP,       -- emails
  ADD COLUMN IF NOT EXISTS part_count       INT64,           -- pages of a PDF; body/header/footer of Word and email
  ADD COLUMN IF NOT EXISTS table_count      INT64,
  ADD COLUMN IF NOT EXISTS image_count      INT64,           -- pictures; icons of embedded files not counted
  ADD COLUMN IF NOT EXISTS field_count      INT64,           -- form fields and content controls
  ADD COLUMN IF NOT EXISTS warning_count    INT64,
  ADD COLUMN IF NOT EXISTS has_attachments  BOOL,
  ADD COLUMN IF NOT EXISTS attachment_count INT64,           -- every file found inside, at every level
  ADD COLUMN IF NOT EXISTS attachment_kinds ARRAY<STRING>,   -- distinct kinds of those files: ["email", "pdf"]
  ADD COLUMN IF NOT EXISTS not_parsed_count INT64,           -- how many of those could not be read
  ADD COLUMN IF NOT EXISTS `schema`         STRING;          -- kct.evidence-structure/3
