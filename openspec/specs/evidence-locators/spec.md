# evidence-locators Specification

## Purpose

Give every piece of parsed evidence an address the assessment can cite and code can check, so
each finding points to an exact place a tester can open.

## Requirements

### Requirement: Address of every unit
Every addressable unit SHALL have a locator, unique within its document: blocks (`p3.b2`,
`body.b14`), table rows (`p3.b5.r4`) and cells (`p3.b5.r4.c3`), email header fields
(`email.from`, `email.to`, `email.cc`, `email.sent_at`, `email.subject`), and, in nested
files, the chain `<evidence file> › <attachment id> › <locator>`.

#### Scenario: Cell in a table of a nested PDF
- **WHEN** `CHG-881.pdf` is attachment `a1.a1` of `EV-12.xlsx` and has a table at `p2.b4`
- **THEN** the cell in row 3, column 2 has the address `EV-12.xlsx › a1.a1 › p2.b4.r3.c2`

#### Scenario: Header row
- **WHEN** a table has a header row
- **THEN** the header row is `r0` and data rows start at `r1`

### Requirement: Human label
Every locator SHALL have a label for people, made by code: the page or section, the kind of
unit, the table's heading or first header cells, and the column name for a cell.

#### Scenario: Label of a cell
- **WHEN** the label of `p3.b5.r4.c3` is asked, in a table under the heading "2. Access list" with column 3 "Status"
- **THEN** it is `page 3, table "2. Access list", row 4, column "Status"`

#### Scenario: Label in a Word file
- **WHEN** the label of `body.b14` is asked, a paragraph under "2. Steps › 2.1 Access"
- **THEN** it is `section "2. Steps › 2.1 Access", paragraph 14`

### Requirement: Evidence as text with addresses
The system SHALL render a parsed document, with its attachments, as plain text where every
unit starts with its address in brackets, attachments are introduced by their id, name and
source, and files that were not parsed are listed with their reason.

#### Scenario: Table rows
- **WHEN** a PDF table `p3.b5` with three data rows is rendered
- **THEN** the text has a line `[p3.b5] table:` with the header cells, then one line per row starting `[p3.b5.r1]`, `[p3.b5.r2]`, `[p3.b5.r3]`

#### Scenario: Not parsed attachment
- **WHEN** an attachment could not be parsed
- **THEN** the text lists its id and name with `not parsed:` and the reason

### Requirement: Resolve a citation
Given an address and a quote, the system SHALL find the unit and say whether the quote is in
it: `verified`, `not_found` (the unit exists, the quote does not), or `unresolvable` (no such
unit). Quotes SHALL be compared after normalising white space, line breaks, quote marks and
dashes. A verified result SHALL give the label, the `source` of a nested file, and the exact
place: the box on the page for PDF units, the cell for Excel, the block for Word and email.

#### Scenario: Verified quote
- **WHEN** `EV-07.pdf › p3.b5.r3` is resolved with the quote `jdoe | Admin | Disabled`
- **THEN** the result is `verified` with the label and the row's box on page 3

#### Scenario: Wrong quote
- **WHEN** the same address is resolved with the quote `jdoe | Viewer`
- **THEN** the result is `not_found`

#### Scenario: Made-up address
- **WHEN** `EV-07.pdf › p9.b1` is resolved and the PDF has 4 pages
- **THEN** the result is `unresolvable`
