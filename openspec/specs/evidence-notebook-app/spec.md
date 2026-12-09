# evidence-notebook-app Specification

## Purpose

Let a tester parse the evidence of a case from Jupyter and look at the JSON, without code.
`StructureApp` in `app/Presentation/structure_viewer.py`, used in
`notebooks/01_evidence_to_json.ipynb`.

## Requirements

### Requirement: List, pick, parse
The app SHALL list the parseable files under a folder, let the tester pick one or more,
take a case id, and parse each picked file with the same action as the API. When the case
id is empty, it SHALL be guessed from the first part of the folder (`KC-0472/` gives
`KC-0472`).

#### Scenario: Parse two files
- **WHEN** the tester lists `KC-0472/`, picks two PDFs and clicks Parse selected
- **THEN** both are parsed for `KC-0472`
- **AND** each line of the status names where its JSON was saved

### Requirement: Show the JSON
After parsing, the app SHALL show a one-line summary of the last file (pages, sections and
where they come from, tables, pictures, attachments, warnings) and its JSON in Jupyter's
own JSON viewer.

#### Scenario: Summary
- **WHEN** a 4-page PDF is parsed
- **THEN** the summary starts with `<file name>: 4 pages`

### Requirement: Errors stay in the app
Errors SHALL be shown in the app, never as a crash of the notebook. One file that fails
MUST NOT stop the others.

#### Scenario: Nothing picked
- **WHEN** Parse selected is clicked with no file or no case id
- **THEN** the app asks to pick files and give the case id, and parses nothing

#### Scenario: One broken file
- **WHEN** two files are picked and one is broken
- **THEN** the other is parsed and the broken one is shown with its error
