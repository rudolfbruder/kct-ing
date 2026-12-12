# Spec Delta

## Purpose

Turn one Excel workbook (`.xlsx`, `.xlsm`) into JSON (`kct.spreadsheet-structure/1`) without
AI, keeping every filled cell with its place, the pictures at full resolution, form controls
and embedded files, so testers and the assessment can point to exact cells.

## ADDED Requirements

### Requirement: Same file, same JSON
Parsing the same workbook twice SHALL give the same JSON.

#### Scenario: Parsed twice
- **WHEN** `EV-12.xlsx` is parsed twice
- **THEN** both JSON documents are equal

### Requirement: Sheets
Every sheet SHALL be listed in workbook order with its name, whether it is visible, hidden or
very hidden, its used range, its merged ranges, its hidden rows and columns, and its blocks.
Hidden sheets SHALL be parsed like visible ones.

#### Scenario: Hidden lookup sheet
- **WHEN** `EV-12.xlsx` has a hidden sheet `Lookup`
- **THEN** `Lookup` is in `sheets` with state `hidden` and its cells

#### Scenario: Empty sheet
- **WHEN** a sheet has no filled cell and no picture
- **THEN** it is listed with no blocks

### Requirement: Cells keep their place and their look
Every filled cell SHALL be kept in exactly one block, with its reference, its text as Excel
shows it, its typed value, its formula when it has one, its merged range, and its bold, fill,
font colour, comment and link when set.

#### Scenario: Merged value next to a label
- **WHEN** `Review!A3` holds `Control owner:` and `Review!C3:F3` is merged and holds `J. Novak`
- **THEN** cell `A3` has text `Control owner:` and cell `C3` has text `J. Novak` and merged `C3:F3`

#### Scenario: Date and percent as shown
- **WHEN** `Review!C5` holds the date 2026-03-31 with format `dd.mm.yyyy` and `C6` holds 0.25 with format `0%`
- **THEN** `C5` has text `31.03.2026` and value `2026-03-31`, and `C6` has text `25%` and value 0.25

#### Scenario: Formula never calculated
- **WHEN** a cell has a formula but the file has no saved value for it
- **THEN** the cell has the formula, value null, and the document has a warning

#### Scenario: Red cell with a comment
- **WHEN** `Review!C11` is filled red and has a comment by M. Kral
- **THEN** the cell has fill `#FF0000` and the comment with its author

### Requirement: Headings, grids and tables
A sheet's cells SHALL be grouped into blocks in reading order: a row whose only filled cell is
bold or merged over three or more columns is a `heading`; filled areas separated by empty rows
are `grid` blocks; Excel defined tables and areas over 200 rows are `table` blocks, whose JSON
holds the column names, the row count and the first 20 rows, with every row in
`tables/<block id>.jsonl`.

#### Scenario: Form with two sections
- **WHEN** a sheet has the title `Access review`, then rows 3–6, an empty row, and rows 8–12
- **THEN** its blocks are a heading and two grids

#### Scenario: Data export
- **WHEN** a sheet holds 300 rows of users under one header row
- **THEN** it is a table with `row_count` 300 and 20 rows in the JSON
- **AND** `tables/<block id>.jsonl` holds all 300 rows

### Requirement: Pictures at full resolution
Every picture placed on a sheet or in a cell SHALL be saved as stored in the file (not a
render of the sheet), with the cells it covers, its `sha256`, format, pixel size and alt text.
Pictures in formats a model cannot read (EMF, WMF) SHALL be saved and marked not readable.

#### Scenario: Pasted screenshot
- **WHEN** a 1920 x 1080 screenshot is shown small over `B16:H32`
- **THEN** the image block has anchor `B16:H32`, width 1920 and height 1080
- **AND** the saved file has the same bytes as the picture in the workbook

#### Scenario: EMF picture
- **WHEN** a sheet holds an EMF picture
- **THEN** it is saved with `readable` false and counted in the coverage

### Requirement: Form controls and text boxes
Checkboxes SHALL be `field` blocks with their label and whether they are checked; cells with a
list validation and a value SHALL be `field` blocks of type dropdown; text boxes SHALL be
`textbox` blocks with their text and anchor.

#### Scenario: Checked checkbox
- **WHEN** a checkbox `Review complete` over `B14` is checked
- **THEN** a field block has control `checkbox`, label `Review complete`, checked true

#### Scenario: Text box
- **WHEN** a text box over `G10:I12` says `Approved by CISO`
- **THEN** a textbox block has that text and anchor `G10:I12`

### Requirement: Embedded files
Files embedded in a sheet SHALL be returned as found attachments with their sheet and cell, in
their original form (unwrapped from OLE packages), and their icons marked as icons.

#### Scenario: Embedded email
- **WHEN** `approval.msg` is embedded as an icon over `Review!H11:I13`
- **THEN** the workbook has attachment `a1` `approval.msg` with sheet `Review` and anchor `H11:I13`, parsed as an email
- **AND** its source says `embedded in EV-12.xlsx (sheet Review, cells H11:I13)`

### Requirement: Coverage
Each workbook SHALL report how many filled cells it has and how many are in blocks, its
pictures, unreadable pictures, pictures in cells, embedded files, charts, hidden sheets, and the
parts of the file the parser did not read.

#### Scenario: Everything captured
- **WHEN** the fake workbook is parsed
- **THEN** `captured` equals `cells`

#### Scenario: Chart
- **WHEN** a sheet holds a chart
- **THEN** `charts` is 1 and no error is raised

### Requirement: Files that cannot be read
A damaged workbook SHALL fail with `InvalidEvidenceError`; a password-protected one SHALL be
reported as encrypted; macros in `.xlsm` files SHALL be ignored with a warning.

#### Scenario: Password-protected workbook
- **WHEN** `EV-13.xlsx` is protected with a password and found inside an email
- **THEN** it is saved as an attachment with `parsed` false and reason encrypted

#### Scenario: Workbook with macros
- **WHEN** `EV-15.xlsm` is parsed
- **THEN** its cells are parsed and a warning says the macros were not read
