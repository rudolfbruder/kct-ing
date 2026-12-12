# Spec Delta

## MODIFIED Requirements

### Requirement: Address of every unit
Every addressable unit SHALL have a locator, unique within its document: blocks (`p3.b2`,
`body.b14`, `s1.b3`), table rows (`p3.b5.r4`) and cells (`p3.b5.r4.c3`), email header fields
(`email.from`, `email.to`, `email.cc`, `email.sent_at`, `email.subject`), sheet cells and ranges
(`Review!C11`, `'Access list'!A3:E3`), and, in nested files, the chain
`<evidence file> › <attachment id> › <locator>`.

#### Scenario: Cell in a table of a nested PDF
- **WHEN** `CHG-881.pdf` is attachment `a1.a1` of `EV-12.xlsx` and has a table at `p2.b4`
- **THEN** the cell in row 3, column 2 has the address `EV-12.xlsx › a1.a1 › p2.b4.r3.c2`

#### Scenario: Header row
- **WHEN** a table has a header row
- **THEN** the header row is `r0` and data rows start at `r1`

#### Scenario: Sheet cell
- **WHEN** cell `C11` of sheet `Review` in `EV-12.xlsx` is cited
- **THEN** its address is `EV-12.xlsx › Review!C11`

#### Scenario: Sheet name with spaces
- **WHEN** cell `A3` of sheet `Access list` is cited
- **THEN** its address is `EV-12.xlsx › 'Access list'!A3`

## ADDED Requirements

### Requirement: Sheet cells in labels, text and citations
Sheet cells SHALL have labels (`sheet "Review", cell C11`, with the row's first text cell and a
table's column name when there are), SHALL appear in the text view with their reference, and
SHALL be resolved like other units, also for table rows kept only in `tables/*.jsonl`.

#### Scenario: Verified cell
- **WHEN** `EV-12.xlsx › Review!C11` is resolved with the quote `1 exception`
- **THEN** the result is `verified` with label `sheet "Review", cell C11 (row "Result:")`

#### Scenario: Row beyond the first 20
- **WHEN** `EV-12.xlsx › Export!A250:C250` is resolved and the table keeps only 20 rows in the JSON
- **THEN** the row is read from `tables/*.jsonl` and checked

#### Scenario: Cell of a merged range
- **WHEN** `Review!C3:F3` is merged and holds `J. Novak`, and `EV-12.xlsx › Review!E3` is resolved
- **THEN** its text is `J. Novak`

#### Scenario: Cell outside the used range
- **WHEN** `EV-12.xlsx › Review!Z999` is resolved
- **THEN** the result is `unresolvable`
