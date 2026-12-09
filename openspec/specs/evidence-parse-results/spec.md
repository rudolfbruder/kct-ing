# evidence-parse-results Specification

## Purpose

Parse one evidence file of a case and record the result: which case, which file, where the
output is, and the JSON. The action is `ParseEvidence`; results are recorded behind the
`ParseResultRepository` contract, in BigQuery (`KCT_RESULTS_DRIVER=bigquery`) or in memory
(the default, nothing kept after a restart).

## Requirements

### Requirement: Parse one file of a case
Parsing `(case_id, path)` SHALL read the file, pick the parser by file extension, parse it,
write the output next to the file and record one result with the case id, the file path,
the file address, the output address, the file's SHA-256, the time in UTC and the JSON.

#### Scenario: A PDF of a case
- **WHEN** `KC-0472/EV-07.pdf` is parsed for case `KC-0472`
- **THEN** `KC-0472/EV-07.structure/structure.json` exists
- **AND** one result for `KC-0472` names that file and that output

### Requirement: Unsupported and broken files
A file no parser reads SHALL fail with `UnsupportedEvidence` and a broken file with
`InvalidEvidenceError`. In both cases nothing MUST be written or recorded, and the output
of an earlier parse stays.

#### Scenario: A Word file
- **WHEN** `KC-0472/notes.docx` is parsed
- **THEN** it fails with `UnsupportedEvidence`
- **AND** no result is recorded

### Requirement: History of parses
Parsing a file again SHALL add a new result; earlier results stay. Results of a case are
read oldest first.

#### Scenario: Parsed twice
- **WHEN** the same file is parsed twice for `KC-0472`
- **THEN** the case has two results, the newer one last

### Requirement: BigQuery results table
With `KCT_RESULTS_DRIVER=bigquery`, results SHALL go to the table `KCT_BQ_TABLE` (default
`evidences`) in `KCT_BQ_DATASET`, made by the migrations. The code MUST NOT create the table.
A refused row MUST fail with `StorageConfigurationError` that suggests running the
migrations. The case id is passed to queries as a parameter, never pasted into SQL.

#### Scenario: Table missing
- **WHEN** the migrations have not run and a result is saved
- **THEN** it fails with `StorageConfigurationError` mentioning `./kct.sh migrate`

#### Scenario: Dataset missing
- **WHEN** the driver is `bigquery` and `KCT_BQ_DATASET` is empty
- **THEN** start-up fails with `StorageConfigurationError`
