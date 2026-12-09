# Evidence structure, version 2 (`kct.evidence-structure/2`)

One evidence file as JSON. Made by `PdfEvidenceInputParser`, without AI: the same file always
gives the same JSON. The JSON Schema is `evidence_structure.v2.json` (made from the pydantic
classes in `app/Domain/Evidence/Data/structured_document.py`; a test keeps them equal).

Saved next to the PDF, with the files it refers to:

```
KC-0472/EV-07.pdf
KC-0472/EV-07.structure/structure.json
KC-0472/EV-07.structure/images/p3_1.png
KC-0472/EV-07.structure/attachments/1_approval.pdf
```

Boxes (`bbox`) are `[x0, top, x1, bottom]` in PDF points (1/72 inch) from the top-left corner
of the page, rounded to 0.1.

## The document

| Key | Type | What |
|---|---|---|
| `schema` | string | `kct.evidence-structure/2` |
| `file` | string | File name |
| `sha256` | string | Of the file's bytes |
| `page_count` | int | |
| `metadata` | object | The PDF's own information, as far as it has it: `title`, `author`, `subject`, `creator`, `producer`, `creationdate`, `moddate`, ... |
| `outline` | object[] | Bookmarks: `title`, `level` (1 = top), `page` |
| `sections_from` | string | `bookmarks`, `headings` or `pages`: what the sections come from |
| `sections` | object | One key per section, in reading order (below) |
| `pages` | object[] | Every page with its blocks (below) |
| `form_fields` | object[] | Fields of a fillable form: `name`, `type` (`text`, `button`, `choice`, `signature`), `value` (a ticked box: `Yes` or the box's own name; not ticked: `Off`) |
| `attachments` | object[] | Files embedded in the PDF (below) |
| `warnings` | string[] | For example `page 4: no text, only a picture (a scan?)` |

## Pages and blocks

A page: `number`, `width`, `height`, `scanned` (a picture over half the page with no text on
it: the text is only in the picture), `blocks` (top to bottom), `links`.

Every block has an `id`: `p3.b2` is the 2nd block from the top of page 3. Ids are stable for
the same file; use them to point at evidence.

| `type` | Keys | What |
|---|---|---|
| `heading` | `text`, `level`, `bbox` | Level 1: text at least 32% bigger than body text; 2: at least 15% bigger; 3: a line all in bold, at most 100 characters, not ending in `:` `.` `,` |
| `paragraph` | `text`, `bbox` | Lines joined with `\n` until a gap bigger than 0.8 x the letter size |
| `table` | `rows`, `bbox` | A table with drawn cell borders, as a list of rows of cells (strings). The first row is the header when the table has one. Text in a cell over several lines is joined with spaces |
| `image` | `file`, `bbox` | A picture, saved as `file` (relative to `structure.json`); `null` when it could not be saved |

A link: `uri`, `text` (the words under it), `bbox`.

## Sections

`sections` is an index over the blocks: each section has `title`, `level`, `page` (where it
starts) and `blocks` (the ids of its blocks, in reading order). Keys are made from the
title: `2. Access list` becomes `2_access_list`; the same title twice gets `_2`.

- From the PDF's bookmarks when it has them (a bookmark's place on the page counts).
- Otherwise from the headings: every heading starts a section.
- Otherwise one section per page: `page_1`, `page_2`, ...
- Blocks before the first section are in `front_matter` (level 0).

## Attachments

`name`, `file` (where the bytes are saved), `size_bytes`, `document`: an embedded PDF is
parsed the same way (up to 3 levels deep), other files have `null`.

## What it does not do (yet)

- Tables without drawn borders come out as paragraphs (each row a line).
- A table that goes on over the next page is two tables.
- Lists are paragraphs, with their bullets or numbers in the text.
- Scanned pages have no text (no OCR).
- Running headers and footers are repeated on every page.

## Versions

Adding a key keeps version 2: add it to the classes, regenerate the `.json`, describe it here.
Renaming or removing a key, or changing what a value means, is version 3 (new files).
