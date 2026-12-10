# Spec Delta

## Purpose

Let a tester see which evidence of each case is parsed, parse the rest after agreeing, and
get links or a local copy of the results, from a chat in the console or the browser.

## ADDED Requirements

### Requirement: Domains, cases and their status
The system SHALL read the bucket as `<domain>/<case>/<files>`: list the domains, the cases of
a domain, and the PDFs of a case, and for each PDF whether it is parsed, when (the newest
parse) and where its JSON is. Reading the status MUST NOT read the JSON column of the results
table.

#### Scenario: One file parsed out of three
- **WHEN** case `IAM/KC-1` has three PDFs and only `EV-07.pdf` was parsed
- **THEN** the case shows `1 ✅ parsed, 2 ⬜ not parsed`
- **AND** `EV-07.pdf` shows ✅, its parse time and its JSON link

#### Scenario: Two domains
- **WHEN** the bucket holds `IAM/KC-1/a.pdf`, `IAM/KC-2/b.pdf` and `CHG/KC-9/c.pdf`
- **THEN** the domains are `CHG` and `IAM`, and `IAM` has the cases `KC-1` and `KC-2`

#### Scenario: File outside a case folder
- **WHEN** a PDF lies at the top of the bucket or directly in a domain folder
- **THEN** it belongs to no case and is not listed

### Requirement: Parse a whole case
Parsing a case SHALL parse its PDFs one by one, only the ones not parsed yet unless every
file is asked for, and report per file OK with the JSON location or FAILED with the error. A
file that fails MUST NOT stop the others.

#### Scenario: One broken file
- **WHEN** a case has one good and one broken PDF, neither parsed
- **THEN** the good one is parsed and recorded, shown with ✅ and its links
- **AND** the broken one is shown with ❌ and its error
- **AND** the summary reads `1 ✅ parsed, 1 ❌ failed`

### Requirement: Parse only after confirmation
The agent's parse tool SHALL parse nothing unless called with `confirmed=true`; without it,
it SHALL return the files it would parse.

#### Scenario: Not confirmed
- **WHEN** the parse tool is called for `IAM/KC-1` without confirmation
- **THEN** it returns the files of `IAM/KC-1` that would be parsed
- **AND** no file is parsed and no result is recorded

### Requirement: Links and downloads
For files in a bucket the agent SHALL give browser links that need a Google login with read
access (`https://storage.cloud.google.com/...`, and a Cloud Console link to the output folder).
It MUST NOT make signed or public links. It SHALL copy a PDF and its output to
`<storage>/downloads/` on request.

#### Scenario: Download a parsed file
- **WHEN** the user asks to download `EV-07.pdf` of `IAM/KC-1`
- **THEN** `downloads/IAM/KC-1/EV-07.pdf` and `downloads/IAM/KC-1/EV-07.structure/structure.json` exist

#### Scenario: Local folder
- **WHEN** the evidence is in a local folder
- **THEN** the links are empty and the paths are given instead

### Requirement: The chat is not stored
`./kct.sh agent` and `./kct.sh agent-web` SHALL keep sessions, artifacts and memory in the
process only; `agent-web` SHALL listen on 127.0.0.1 only.

#### Scenario: Restart
- **WHEN** the agent is stopped and started again
- **THEN** the new chat starts empty and no session file was written
