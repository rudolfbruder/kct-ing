# Spec Delta

## MODIFIED Requirements

### Requirement: Unsupported and broken files
A file no parser reads SHALL fail with `UnsupportedEvidence` and a broken file with
`InvalidEvidenceError`. In both cases nothing MUST be written or recorded, and the output
of an earlier parse stays. PDF, Word (`.docx`), email (`.msg`, `.eml`) and Excel (`.xlsx`,
`.xlsm`) files are read.

#### Scenario: A Word file
- **WHEN** `KC-0472/notes.docx` is parsed
- **THEN** it is parsed as a Word document and one result is recorded

#### Scenario: A Visio file
- **WHEN** `KC-0472/plan.vsdx` is parsed
- **THEN** it fails with `UnsupportedEvidence`
- **AND** no result is recorded

#### Scenario: An Excel file
- **WHEN** `IAM/KC-0472/EV-12.xlsx` is parsed
- **THEN** it is parsed as a spreadsheet and one result is recorded

#### Scenario: An old Excel file
- **WHEN** `IAM/KC-0472/EV-11.xls` is parsed
- **THEN** it fails with `UnsupportedEvidence`

## ADDED Requirements

### Requirement: Summary of spreadsheets
The summary of a workbook SHALL use the same columns: `kind` `spreadsheet`, `part_count` the
number of sheets, `image_count` without icons and unreadable pictures, `field_count` the
checkboxes and dropdowns.

#### Scenario: Workbook summary
- **WHEN** `EV-12.xlsx` with 3 sheets, 1 screenshot, 1 checkbox and an embedded email is parsed
- **THEN** its row has `kind` `spreadsheet`, `part_count` 3, `image_count` 1, `field_count` at least 1, `attachment_kinds` `email`
