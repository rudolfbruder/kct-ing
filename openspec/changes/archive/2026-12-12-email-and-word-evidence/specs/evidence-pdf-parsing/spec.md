# Spec Delta

## MODIFIED Requirements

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

### Requirement: Blocks per page in reading order
Each page SHALL be a part of kind `page` and list its blocks from top to bottom. A block is a
heading, a paragraph, a table or an image, with a box `[x0, top, x1, bottom]` in points from
the top-left corner and an id `p<page>.b<n>` (page 3, block 2 is `p3.b2`). The JSON follows
contract `kct.evidence-structure/3`.

#### Scenario: Block ids
- **WHEN** page 3 has a heading above a paragraph
- **THEN** the heading is `p3.b1` and the paragraph `p3.b2`
