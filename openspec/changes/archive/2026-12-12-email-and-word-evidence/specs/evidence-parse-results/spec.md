# Spec Delta

## MODIFIED Requirements

### Requirement: Unsupported and broken files
A file no parser reads SHALL fail with `UnsupportedEvidence` and a broken file with
`InvalidEvidenceError`. In both cases nothing MUST be written or recorded, and the output
of an earlier parse stays. PDF, Word (`.docx`) and email (`.msg`, `.eml`) files are read.

#### Scenario: A Word file
- **WHEN** `KC-0472/notes.docx` is parsed
- **THEN** it is parsed as a Word document and one result is recorded

#### Scenario: A Visio file
- **WHEN** `KC-0472/plan.vsdx` is parsed
- **THEN** it fails with `UnsupportedEvidence`
- **AND** no result is recorded

## ADDED Requirements

### Requirement: Summary of each parsed file
Each result SHALL carry a summary counted by code from the JSON (kind, title, counts of parts,
tables, pictures, fields, warnings, attachments of all levels with their kinds and how many
could not be read). In BigQuery these are columns of `evidences`; rows written before the
change have them empty.

#### Scenario: Icons are not pictures
- **WHEN** a Word document shows an embedded email as an icon
- **THEN** the icon is not counted in `image_count`

#### Scenario: Email with attachments
- **WHEN** an email with a screenshot in the body, a PDF and an attached email is parsed
- **THEN** its row has `kind` `email`, `title` the subject, `sender` and `sent_at` filled
- **AND** `has_attachments` is true, `attachment_count` is 2, `attachment_kinds` is `email, pdf`, `image_count` is 1

#### Scenario: Unreadable attachment counted
- **WHEN** a Word document embeds a `.vsdx` file
- **THEN** its row has `not_parsed_count` 1

#### Scenario: Find cases by summary
- **WHEN** someone asks which files of case `KC-0472` contain emails
- **THEN** a query on `attachment_kinds` or `kind` answers it without reading the JSON
