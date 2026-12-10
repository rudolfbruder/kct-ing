# Spec Delta

## Purpose

Read the pictures of a parsed evidence file with an AI model, so the text and values that
exist only in scans, screenshots and stamps can be found, cited by block id and checked.

## ADDED Requirements

### Requirement: Analyse the pictures of one parsed file
Analysing `(case_id, path)` SHALL read the parsed output of that file and analyse every
picture block it lists, including pictures of embedded PDFs. The file MUST have been parsed
first.

#### Scenario: Parsed file with three pictures
- **WHEN** `KC-0472/EV-07.pdf` was parsed and has three saved pictures
- **THEN** the analysis lists three pictures, each with its block id and picture file

#### Scenario: File not parsed yet
- **WHEN** the pictures of a file without `structure.json` are analysed
- **THEN** it fails with a message that the file must be parsed first
- **AND** nothing is written or recorded

### Requirement: What is found per picture
For each analysed picture the result SHALL hold its kind (screenshot, scan, logo,
signature, stamp, chart, photo or other), a short description, all text visible in it as
written, and key values as name and value pairs (dates, user names, approvals, ticket ids,
settings).

#### Scenario: Screenshot of a user list
- **WHEN** a picture is a screenshot showing user `jdoe` disabled on 2026-03-31
- **THEN** its kind is `screenshot`
- **AND** its text contains `jdoe`
- **AND** its key values include the date `2026-03-31`

#### Scenario: Picture without text
- **WHEN** a picture shows a chart with no readable text
- **THEN** its text is empty and its key values are an empty list

### Requirement: Noise is skipped
Logos and decorations SHALL be marked as skipped with a reason, and get no text or key
values. A picture whose bytes appear on more than one page of the same file, or that is
smaller than 2 cm on both sides, MUST be skipped without calling the model.

#### Scenario: Logo on every page
- **WHEN** the same logo picture is on all four pages
- **THEN** all four are skipped with the reason `repeated on several pages`
- **AND** the model is not called for them

#### Scenario: Model finds a decoration
- **WHEN** the model says a picture is only a decoration
- **THEN** the picture is skipped with the reason given by the model

### Requirement: Pictures that cannot be analysed
A picture block without a saved file, or with a file format the model does not accept,
SHALL be listed as skipped with the reason. A model error on one picture MUST be recorded
for that picture and MUST NOT stop the other pictures.

#### Scenario: Picture not saved by the parser
- **WHEN** a picture block has no file
- **THEN** it is listed as skipped with the reason `not saved by the parser`

#### Scenario: Model error on one picture
- **WHEN** the model fails on the second of three pictures
- **THEN** the first and third are analysed
- **AND** the second is listed with the error

### Requirement: Same picture is analysed once
Pictures with the same bytes in one file SHALL be analysed by one model call; every block
showing that picture gets the same result.

#### Scenario: One screenshot on two pages
- **WHEN** the same screenshot is in blocks `p2.b3` and `p5.b1` and is not noise
- **THEN** the model is called once
- **AND** both blocks have the same text

### Requirement: Image analysis JSON next to the parse output
The analysis SHALL be written as `image_analysis.json` in the file's output folder
(`KC-0472/EV-07.structure/`), following the contract `kct.image-analysis/1`. It names the
evidence file, its SHA-256, the model, the time in UTC, and one entry per picture block.

#### Scenario: Analysing again
- **WHEN** a file's pictures are analysed a second time
- **THEN** `image_analysis.json` holds only the second analysis

#### Scenario: Parsing again
- **WHEN** a file that was analysed is parsed again
- **THEN** its `image_analysis.json` is gone until the pictures are analysed again

### Requirement: One record per picture
Each analysed or skipped picture SHALL be recorded with the case id, the evidence file,
the block id, the picture file and its SHA-256, kind, description, whether it was skipped
and why, text, key values, model and time. Records are added, never changed: the newest
analysis of a file is the current one.

#### Scenario: Records of a case
- **WHEN** the pictures of two files of `KC-0472` are analysed
- **THEN** the records of `KC-0472` hold the pictures of both files

### Requirement: Console agent
A tester SHALL be able to start a chat agent in the terminal that lists the parsed files
of a case, analyses the pictures of a file on request, and answers questions from the
stored analysis, naming the block id of each picture it uses.

#### Scenario: Ask in the console
- **WHEN** the tester asks "analyse the pictures of KC-0472/EV-07.pdf"
- **THEN** the agent runs the analysis and answers with a summary per picture and its block id

#### Scenario: Question about a stored analysis
- **WHEN** the tester asks "who approved the change in EV-07?" after the analysis
- **THEN** the agent answers from the stored analysis and names the block id it used
- **AND** it says so when no picture holds the answer

### Requirement: Evidence stays in the bank's cloud
Pictures SHALL be sent only to the configured model on Vertex AI in the configured project
and EU region, using the machine's Google login. Picture content and found text MUST NOT be
written to logs.

#### Scenario: Region setting
- **WHEN** the Vertex AI region is not set
- **THEN** an EU region is used
