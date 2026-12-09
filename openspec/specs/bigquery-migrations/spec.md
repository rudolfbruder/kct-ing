# bigquery-migrations Specification

## Purpose

Create and change the BigQuery tables of KCT from reviewed SQL files, like Laravel
migrations, so the application's account only needs to insert and read. Files are in
`database/migrations/`, run with `./kct.sh migrate` (`app/Support/bigquery_migrator.py`).

## Requirements

### Requirement: Each file runs once, in order
Migration files `NNN_<name>.sql` SHALL run in number order, each only once. Each run is
recorded in the table `migrations` of the dataset with its batch number; all files of one
`migrate` share a batch. `{dataset}` in a file is replaced by the dataset as
`project.dataset`.

#### Scenario: New file after a first run
- **WHEN** 001 and 002 ran in batch 1 and 003 is added
- **THEN** the next `migrate` runs only 003, in batch 2

#### Scenario: Nothing to run
- **WHEN** every file has run
- **THEN** `migrate` runs nothing and says so

### Requirement: Status and dry run
`./kct.sh migrate --status` SHALL list every file as ran or pending.
`./kct.sh migrate --pretend` SHALL print the SQL that would run and run nothing.

#### Scenario: Pretend
- **WHEN** 003 is pending and `--pretend` is used
- **THEN** the SQL of 003 is printed and no table changes

### Requirement: Settings
The dataset SHALL come from `KCT_BQ_DATASET` (and `KCT_PROJECT_ID`, `KCT_BQ_LOCATION`). An
empty dataset MUST stop with a message, without connecting. The dataset itself must
already exist.

#### Scenario: Dataset not set
- **WHEN** `KCT_BQ_DATASET` is empty
- **THEN** `migrate` prints that the dataset must be set and exits with an error code

### Requirement: Tables of KCT
The migrations SHALL create these append-only tables, each partitioned by date and
clustered by `case_id`: `cases`, `test_steps`, `test_plans`, `control_details`,
`evidences`, `runs`, `run_step_results`. A change adds a new row; the newest row is the
current one. Today only `evidences` is written by the code.

#### Scenario: Changing a table
- **WHEN** a column must be added
- **THEN** a new numbered file with `ALTER TABLE ... ADD COLUMN` is added
- **AND** no file that has run is edited
