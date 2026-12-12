# evidence-word-parsing Specification

## Purpose

Read Word (`.docx`) evidence into the evidence JSON, without AI.

## Requirements

### Requirement: Content as blocks
A Word file SHALL give a body part with headings (with level), paragraphs, list items, tables
(merged cells joined) and pictures in reading order, and header and footer parts when present.

#### Scenario: Procedure document
- **WHEN** `EV-09_procedure.docx` has a heading "2. Steps", two paragraphs and a table
- **THEN** the body part has a heading block of level 1, two paragraph blocks and a table block

### Requirement: Form fields
Content controls SHALL become `field` blocks with their kind and value: checkbox (checked or
not), dropdown (the chosen value), date (the date).

#### Scenario: Sign-off checkbox
- **WHEN** the document has a ticked checkbox labelled "Reviewed"
- **THEN** a field block says `control: checkbox`, `checked: true`, `label: Reviewed`

### Requirement: Comments and text boxes
Comments SHALL be listed with author, text and the id of the block they refer to; text in text
boxes SHALL become paragraph blocks.

#### Scenario: Reviewer comment
- **WHEN** a paragraph has a comment by M. Kral "see ticket"
- **THEN** the document's comments list it with author M. Kral, text "see ticket" and that paragraph's block id

### Requirement: Embedded files
Files embedded in a Word document SHALL be listed as attachments with the block where they
appear.

#### Scenario: Embedded email
- **WHEN** an email is embedded as an icon after paragraph `body.b5`
- **THEN** attachment `a1` has `location.kind: word_embedded` and `location.block: body.b5`

#### Scenario: File inserted as an object
- **WHEN** a PDF was inserted with Insert > Object > From file (stored in an OLE package)
- **THEN** the attachment is the original PDF with its original name, parsed as a PDF

#### Scenario: Old Office object
- **WHEN** an Excel 97 workbook is embedded
- **THEN** it is saved as `.xls` and listed with `parsed: false` and reason `old Office format`

#### Scenario: Linked file
- **WHEN** a file is only linked by a network path, not embedded
- **THEN** the attachment lists the path with `parsed: false` and reason `linked file, not inside the document`

#### Scenario: Icon of an embedded file
- **WHEN** an embedded email is shown as an icon
- **THEN** the icon picture is an image block marked `icon: true`
