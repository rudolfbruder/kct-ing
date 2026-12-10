# Spec Delta

## MODIFIED Requirements

### Requirement: Tables of KCT
The migrations SHALL create these append-only tables, each partitioned by date and
clustered by `case_id`: `cases`, `test_steps`, `test_plans`, `control_details`,
`evidences`, `image_analyses`, `runs`, `run_step_results`. A change adds a new row; the
newest row is the current one. Today only `evidences` and `image_analyses` are written by
the code.

#### Scenario: Changing a table
- **WHEN** a column must be added
- **THEN** a new numbered file with `ALTER TABLE ... ADD COLUMN` is added
- **AND** no file that has run is edited

#### Scenario: Image analyses table
- **WHEN** `./kct.sh migrate` runs on a dataset that already has migrations 001 to 007
- **THEN** only `008_create_image_analyses_table` runs and creates `image_analyses`
