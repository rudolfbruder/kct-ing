# evidence-nested-attachments Specification

## Purpose

Parse files attached to or embedded in evidence, of any type and at any depth, so nothing in
a case is invisible to the check.

## Requirements

### Requirement: Attachments are parsed by their type
Every attachment found in a parsed file SHALL be parsed with the parser of its type, and its
attachments in turn up to the depth limit, and SHALL appear in its parent's `attachments` with
`location`, `path`, `source`, `file`, `sha256` and its parsed `document` inline.

#### Scenario: PDF attached to an email inside a Word file
- **WHEN** `EV-07.docx` embeds `approval.msg`, which has `CHG-881.pdf` attached
- **THEN** the Word JSON has attachment `a1` with an email document
- **AND** that email has attachment `a1.a1` with a PDF document and its pages
- **AND** `a1.a1` has path `EV-07.docx, approval.msg, CHG-881.pdf`
- **AND** its source names the PDF, the email's subject, sender and date, and `EV-07.docx`

### Requirement: Evidence map of a case
The system SHALL give, for a case, every evidence file and, nested under it, every attachment
with its id, name, kind, where it was found, and whether it was parsed or why not, as data and
as an indented text.

#### Scenario: Case with a nested email
- **WHEN** case `IAM/KC-0472` has `EV-12.xlsx` with an embedded email that has a PDF and a `.vsdx` attached
- **THEN** the map lists `EV-12.xlsx`, under it `a1 approval.msg`, under that `a1.a1 CHG-881.pdf` and `a1.a2 plan.vsdx` marked not parsed with its reason

### Requirement: Attachments never fail the parent
An attachment that cannot be parsed SHALL be saved and listed with `parsed: false` and a
`reason`; the parent file SHALL still be parsed.

#### Scenario: Unknown type
- **WHEN** an email has `plan.vsdx` attached
- **THEN** the email is parsed
- **AND** `plan.vsdx` is saved and listed with `parsed: false` and reason `no parser for .vsdx`

#### Scenario: Broken attachment
- **WHEN** an attached PDF is damaged
- **THEN** it is listed with `parsed: false` and the parser's error as reason

### Requirement: Limits
Parsing SHALL stop going deeper after the configured depth (default 2: attachments, and
their pictures and files), SHALL not open a
file larger than the configured size, and SHALL not open a file whose sha256 is already in
its chain of parents.

#### Scenario: Email attached to itself
- **WHEN** an email contains a copy of itself as attachment
- **THEN** the copy is listed with `parsed: false` and reason `already in the chain`

#### Scenario: Too deep
- **WHEN** a PDF attached to an email in a Word file has a file embedded (level 3)
- **THEN** that file is saved and listed with `parsed: false` and reason `deeper than 2 levels`

### Requirement: Type from content
The type of a file SHALL be taken from its content, the extension only when the content does
not tell.

#### Scenario: Wrong extension
- **WHEN** an attachment named `scan.pdf` is an Outlook message
- **THEN** it is parsed as an email
- **AND** a warning names the mismatch
