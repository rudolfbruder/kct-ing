# Evidence structure, version 3 (`kct.evidence-structure/3`)

One evidence file as JSON: a PDF, a Word document (`.docx`) or an email (`.msg`, `.eml`), with
the files found inside it parsed the same way. Made without AI: the same file always gives
the same JSON. The JSON Schema is `evidence_structure.v3.json` (made from the pydantic classes
in `app/Domain/Evidence/Data/structured_document.py`; a test keeps them equal). Excel has its
own schema with the same header: `spreadsheet_structure.v1.md`.

Saved next to the evidence file, with the files it refers to:

```
IAM/KC-0472/EV-14.docx
IAM/KC-0472/EV-14.structure/structure.json
IAM/KC-0472/EV-14.structure/images/body_1.png             pictures of the document
IAM/KC-0472/EV-14.structure/attachments/a1_approval.msg   files found inside, at every level
IAM/KC-0472/EV-14.structure/attachments/a1/images/...     pictures of attachment a1
```

## What changed from version 2

- `pages` became `parts`: a part is a PDF page (`p1`, `p2`, ...), or the `body`, `header` and
  `footer` of a Word document, or the `body` of an email. `page_count` is gone (count the
  parts of kind `page`).
- New keys: `kind`, `size_bytes`, `title`, `email`, `comments`.
- Table rows are objects with an id: `{"id": "p3.b5.r2", "cells": [...]}`.
- New block types `list_item` and `field`; pictures have `sha256`, `width`, `height`,
  `alt_text`, `icon`.
- Attachments of any kind are parsed (not only PDFs), with `id`, `kind`, `location`, `path`,
  `source`, `parsed` and `reason`.
- Sections point at a `part` instead of a `page`; `sections_from` `pages` is now `parts`.

## The document

| Key | Type | What |
|---|---|---|
| `schema` | string | `kct.evidence-structure/3` |
| `kind` | string | `pdf`, `word` or `email` (found from the content, not the name) |
| `file` | string | File name |
| `sha256`, `size_bytes` | string, int | Of the file's bytes |
| `title` | string or null | The email subject, else the document's own title, else its first heading |
| `metadata` | object | The file's own information: `title`, `author`, `creationdate`, ... |
| `email` | object or null | Emails only (below) |
| `outline` | object[] | PDF bookmarks: `title`, `level` (1 = top), `page` |
| `sections_from` | string | `bookmarks`, `headings` or `parts`: what the sections come from |
| `sections` | object | One key per section, in reading order (below) |
| `parts` | object[] | Every part with its blocks (below) |
| `form_fields` | object[] | Fields of a fillable PDF form: `name`, `type` (`text`, `button`, `choice`, `signature`), `value` |
| `comments` | object[] | Word comments: `author`, `text`, `block` (the id of the block they are on) |
| `attachments` | object[] | Files found inside (below) |
| `warnings` | string[] | For example `page 4: no text, only a picture (a scan?)` |

## Parts and blocks

A part: `id`, `kind` (`page`, `body`, `header`, `footer`), and for pages `number`, `width`,
`height` (points) and `scanned` (a picture over half the page with no text on it). Then
`blocks` in reading order and `links` (`uri`, `text`, `bbox`).

Every block has an `id`: `<part>.b<n>`, so `p3.b2` is the 2nd block of page 3 and `body.b14`
the 14th block of a Word or email body. Ids are stable for the same file; use them to point
at evidence. PDF blocks have a `bbox` `[x0, top, x1, bottom]` in points from the top-left
corner of the page; Word and email blocks have none.

| `type` | Keys | What |
|---|---|---|
| `heading` | `text`, `level` | PDF: bigger or bold text. Word: the Heading and Title styles. Email: `<h1>`–`<h6>` |
| `paragraph` | `text` | Text; lines joined with `\n` |
| `list_item` | `text`, `level` | One item of a bulleted or numbered list (level 1 = not indented) |
| `table` | `title`, `rows` | Rows `{id, cells, bbox}` (`bbox` only in PDFs); `r0` is the first row, usually the column names. Cell n of a row is addressed as `<row id>.c<n>`, counted from 1. A first row merged over the whole width (Word) is the table's `title` instead of a row |
| `image` | `file`, `sha256`, `width`, `height`, `alt_text`, `icon` | A picture, saved as `file` (relative to `structure.json`). `icon` is true for the icon Word shows for an embedded file; those are not evidence |
| `field` | `control`, `label`, `value`, `checked` | A form control: `checkbox` (`checked` true or false), `dropdown` and `text` (`value`), `date` (`value` as an ISO date) |

## Email

`email`: `from` and `to`, `cc`, `bcc` (each `name`, `address`), `sent_at` and `received_at`
(UTC, ISO 8601), `subject`, `message_id`, `in_reply_to`, `importance`. The body is the part `body`: the HTML body turned into blocks (the
plain-text body when there is no HTML). Pictures shown in the body are image blocks where they
appear; other files are attachments.

## Sections

`sections` is an index over the blocks: each section has `title`, `level`, `part` (where it
starts) and `blocks` (the ids of its blocks, in reading order). Keys are made from the title:
`2. Access list` becomes `2_access_list`; the same title twice gets `_2`.

- PDF: from the bookmarks when it has them; otherwise from the headings; otherwise one
  section per page (`page_1`, ...).
- Word and email: from the headings; otherwise one section per part (`body`, ...).
- Blocks before the first section are in `front_matter` (level 0).

## Attachments

Files found inside the document: embedded in a PDF, attached to an email, inserted into a Word
document. Each one is saved and, when it can be read, parsed by the parser of its own kind;
its `document` is then the full JSON of that file in the schema of its kind (this one, or
`kct.spreadsheet-structure/1` for a workbook; see its `schema`), with its own `attachments`. Two levels are parsed (attachments, and the files and pictures inside them);
anything deeper is saved and listed, not opened.

| Key | What |
|---|---|
| `id` | `a1`, `a2`, ...; an attachment of `a1` is `a1.a1` |
| `name`, `kind` | Its file name, and its kind found from the content (`pdf`, `email`, `image`, `old_office`, ...) |
| `file`, `size_bytes`, `sha256` | Where it is saved; `file` is null for a linked file |
| `location` | `kind` (`pdf_embedded`, `email_attachment`, `word_embedded`, `word_linked`, `word_imported`, `spreadsheet_embedded`, `spreadsheet_linked`), `index` (1 = first), `block` (Word: the block it sits in), `target` (the path of a linked file), `sheet` and `anchor` (Excel: the sheet and the cells its icon covers) |
| `path` | The file names from the evidence file down to it: `["EV-14.docx", "approval.msg", "CHG-881.pdf"]` |
| `source` | One sentence on where it was found: `PDF 'CHG-881.pdf' attached to the email 'RE: CHG-881' (Mark Kral, 31.03.2026), which is embedded in EV-14.docx` |
| `parsed` | Whether `document` holds its parsed content |
| `reason_code`, `reason` | Why not: `no_parser`, `picture` (read by the image analysis), `too_deep`, `too_big`, `seen_before` (a loop), `encrypted`, `old_office`, `linked`, `broken` |
| `document` | Its parsed content, or null |

## Pointing at evidence

A place in the evidence is written `<evidence file> › <attachment id> › <block, row or cell id>`,
for example `EV-12.docx › a1.a1 › p2.b4.r3.c2` (page 2, 4th block, row 3, cell 2 of the PDF that
is attached to the email embedded in `EV-12.docx`). Without an attachment id it is the evidence
file itself: `EV-07.pdf › p3.b5.r4`. Email header fields are `email.from`, `email.to`,
`email.cc`, `email.bcc`, `email.subject`, `email.sent_at`.

The assessment does not count pages or lines. It reads the evidence as text in which every
unit starts with its address (`queries.evidence_text(domain, case)`) and copies the address.
Code then checks each citation (`queries.resolve(case, address, quote)`): `verified` (the
quote is in that unit), `not_found` (the unit exists, the quote does not) or `unresolvable`
(no such unit). Quotes are compared after normalising white space, quote marks and dashes. A
verified citation comes back with a label for people (`page 3, table "2. Access list", row 4,
column "Status"`), the `source` of a nested file, and for PDFs the box on the page.

## What it does not do (yet)

- PDF: tables without drawn borders come out as paragraphs; a table that goes on over the next
  page is two tables; lists are paragraphs; scanned pages have no text (no OCR); running
  headers and footers are repeated on every page.
- PowerPoint, old Office files (`.doc`, `.xls`) and archives are saved, not parsed.

## Versions

Adding a key keeps version 3: add it to the classes, regenerate the `.json`, describe it here.
Renaming or removing a key, or changing what a value means, is version 4 (new files).
Version 2 (`evidence_structure.v2.md`) stays for JSON written before.
