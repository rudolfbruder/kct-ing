# evidence-pdf-parsing Specification

## Purpose

Turn one evidence PDF into JSON (`kct.evidence-structure/2`, described in
`docs/contracts/evidence_structure.v2.md`) without AI, so testers and later the AI can point
to exact places in the evidence by block id. Implemented by `PdfEvidenceInputParser` behind
the `EvidenceInputParser` contract.

## Requirements

### Requirement: Same file, same JSON
The parser SHALL use no AI and no randomness. Parsing the same bytes MUST always give the
same JSON, including block ids and section keys.

#### Scenario: Parsing twice
- **WHEN** the same PDF is parsed twice
- **THEN** both JSON documents are equal

### Requirement: Document facts
The JSON SHALL hold the file name, the SHA-256 of the file, the page count, and the PDF's
metadata (title, author, ...) with lower-case keys and empty values left out.

#### Scenario: Metadata keys
- **WHEN** the PDF has the metadata entry `/Author`
- **THEN** the JSON has `metadata.author` with its value

### Requirement: Blocks per page in reading order
Each page SHALL be a part of kind `page` and list its blocks from top to bottom. A block is a
heading, a paragraph, a table or an image, with a box `[x0, top, x1, bottom]` in points from
the top-left corner and an id `p<page>.b<n>` (page 3, block 2 is `p3.b2`). The JSON follows
contract `kct.evidence-structure/3`.

#### Scenario: Block ids
- **WHEN** page 3 has a heading above a paragraph
- **THEN** the heading is `p3.b1` and the paragraph `p3.b2`

### Requirement: Tables with drawn borders
A table with drawn borders SHALL become one table block with its rows as lists of cell
texts. Its text MUST NOT also appear in a paragraph.

#### Scenario: Ruled table
- **WHEN** a page has a table with borders and 5 rows
- **THEN** the page has a table block with 5 rows
- **AND** no paragraph on that page contains the table's cell texts

#### Scenario: Table without borders
- **WHEN** a table has no drawn borders
- **THEN** its lines come out as paragraph text (known limit)

#### Scenario: Table over two pages
- **WHEN** a table continues on the next page
- **THEN** each page has its own table block (known limit; tables are not joined)

### Requirement: Headings
A line SHALL be a heading when its letters are at least 15% bigger than the body text (the
letter size used most in the document), or when it is all bold, at most 100 characters and
does not end in `:`, `.` or `,`. Level 1 is much bigger text, level 2 bigger text, level 3
bold text of body size.

#### Scenario: Bold label is not a heading
- **WHEN** a bold line reads "Reviewer:"
- **THEN** it is part of a paragraph, not a heading

### Requirement: Paragraphs
Lines that are not headings and not in a table SHALL be joined into paragraphs. A gap
bigger than 0.8 times the letter size, or a heading, starts a new paragraph. Lists stay
paragraphs, with their bullets in the text.

#### Scenario: Gap between lines
- **WHEN** two groups of lines are separated by an empty line
- **THEN** they are two paragraph blocks

### Requirement: Pictures and scans
Every picture SHALL be an image block. When its bytes can be read, the picture is saved
as `images/p<page>_<n>.<ext>` and the block names that file; otherwise `file` is null. A
page whose picture covers more than half of it with no text on the picture SHALL be marked
`scanned` and get a warning, because its text is only in the picture (no OCR).

#### Scenario: Scanned page
- **WHEN** a page is one full-page picture with only a footer line of text
- **THEN** the page has `scanned: true`
- **AND** `warnings` says the page has no text, only a picture

### Requirement: Sections
The JSON SHALL group block ids into sections, taken from the PDF's bookmarks when it has
any, else from the headings, else one section per page; `sections_from` says which. Each
block belongs to the last section that starts above it. Blocks before the first section go
to `front_matter`. Section keys are made from titles (`3.1 Přehľad účtov` becomes
`3_1_prehlad_uctov`); a repeated key gets `_2`, `_3`.

#### Scenario: Bookmarks win
- **WHEN** a PDF has bookmarks and headings
- **THEN** `sections_from` is `bookmarks` and the sections follow the bookmarks

#### Scenario: No bookmarks, no headings
- **WHEN** a PDF has neither
- **THEN** `sections_from` is `pages` with keys `page_1`, `page_2`, ...

### Requirement: Links and form fields
Web links SHALL be listed per page with their address and the words under them. Fillable
form fields SHALL be listed with name, type (text, button, choice, signature, other) and
value; a ticked box has the value of its state without the leading `/`.

#### Scenario: Ticked check box
- **WHEN** the form field "Approved" is ticked
- **THEN** it is listed with type `button` and value `Yes`

### Requirement: Embedded files
Files embedded in the PDF SHALL be saved as `attachments/<id>_<name>` and listed with the
shared attachment shape (`location.kind: pdf_embedded`). Each embedded file SHALL be parsed by
the parser of its type (not only PDFs), following the rules of `evidence-nested-attachments`.
A broken embedded file MUST give `parsed: false` with a reason, not a failure of the whole file.

#### Scenario: Embedded PDF
- **WHEN** a PDF has an approval PDF embedded
- **THEN** the attachment holds the approval's own parsed document

#### Scenario: Embedded email
- **WHEN** a PDF has an Outlook message embedded
- **THEN** the attachment holds the email's parsed document with its sender and body

#### Scenario: Broken embedded PDF
- **WHEN** an embedded PDF cannot be read
- **THEN** the parent is still parsed and the attachment has `parsed: false` with the error as reason

### Requirement: Unreadable files
A file that is not a readable PDF SHALL raise `InvalidEvidenceError` naming the file.

#### Scenario: Not a PDF
- **WHEN** the bytes are not a PDF
- **THEN** parsing fails with `InvalidEvidenceError`
