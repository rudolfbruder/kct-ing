# Evidence structure, version 1 (`kct.evidence-structure/1`)

The JSON that `kct.evidence.parse_evidence` writes for one evidence file, as
`<storage>/structure/<file name>/structure.json` (and `POST /api/v1/evidence/parse` returns).
It is made without AI: the same file always gives the same JSON. Paths in it (`file`) are
relative to the folder of `structure.json`.

In code it is `StructuredDocumentData` (`app/Domain/Evidence/Data/structured_document.py`,
pydantic); its JSON Schema is `evidence_structure.v1.json` next to this file. Numbers in
`bbox` and `column_edges` are always written as decimals (`56.0`).

Positions (`bbox`, `column_edges`) are in PDF points (1/72 inch), measured from the top-left
corner of the page: `[x0, top, x1, bottom]`. Pages are numbered from 1.

## The document

| Key | Type | What |
|---|---|---|
| `schema` | string | `kct.evidence-structure/1` |
| `parser` | string | Name and version of the parser, `kct-pdf-structure/1` |
| `file` | string | File name of the evidence |
| `kind` | string | `pdf` (only PDF in this version) |
| `sha256`, `size_bytes` | string, int | Of the evidence file |
| `page_count` | int | |
| `text_layer` | bool | false when no page has text (a scanned document) |
| `scanned_pages` | int[] | Pages with no text and a picture over at least half of the page |
| `metadata` | object | From the PDF's Info dictionary: `title`, `author`, `subject`, `creator`, `producer`, `creationdate`, `moddate` (only those present) |
| `outline` | object[] | The PDF's bookmarks: `title`, `level` (1 = top), `page` (null when it points nowhere) |
| `sections_from` | string | `bookmarks`, `headings` or `pages`: how the sections were found |
| `pages` | object[] | Per page: `number`, `width`, `height`, `words`, `images`, `text_layer`, `scanned` |
| `repeated_lines` | object[] | Running headers and footers, left out of the sections: `text` (of the first page), `variants` (how many different texts, e.g. "Page 1 of 4", "Page 2 of 4"), `position` (`top`/`bottom`), `pages` |
| `repeated_images` | object[] | Pictures on most pages (logos), left out of the sections: picture keys (below) and `pages` |
| `sections` | object | The content: one key per section, in reading order (below) |
| `links` | object[] | Web links (below) |
| `form_fields` | object[] | Fields of a fillable PDF form (below) |
| `attachments` | object[] | Files embedded in the PDF (below) |
| `warnings` | string[] | What a reader should know, e.g. a scanned page or a picture that could not be saved |

## Sections

The key is made from the title: lower case, letters and digits, `_` between words, at most
60 characters (`2. Access list` gives `2_access_list`); a second section with the same title
gets `_2`. Sections by page are `page_1`, `page_2`, ... Content before the first heading is
in `front_matter`.

| Key | Type | What |
|---|---|---|
| `title` | string | The heading or bookmark text, as in the file |
| `level` | int | 1 = top level; 0 for `front_matter` |
| `parent` | string or null | Key of the section this one is part of |
| `source` | string | `bookmark`, `heading`, `page` or `start` |
| `pages` | [int, int] | First and last page |
| `blocks` | object[] | The content, in reading order |

## Blocks

Every block has `id` (`p3.b2`: page 3, 2nd block that starts on that page; stable for the
same file), `type`, `page` (where it starts) and `bbox`.

| `type` | Extra keys |
|---|---|
| `paragraph` | `text`: the lines of the file, joined with `\n` |
| `heading` | `text`, `level`: a heading inside a section (only when sections come from bookmarks and the heading has no bookmark) |
| `table` | `header` (string[] or null when the first row is not a header), `rows` (string[][]), `columns`, `pages` (all pages the table is on), `detected_by` (`ruled_grid`: drawn borders; `aligned_columns`: columns by spacing only), `column_edges` (x of each column border, on the first page) |
| `list` | `ordered` (true for numbers or letters, false for bullets), `items`: `marker` (as in the file: `•`, `1.`, `a)`), `text` (without the marker; a wrapped item joined with a space), `level` (1, or more when indented). A list has at least two items |
| `image` | `file` (null when the format cannot be saved), `format` (`png`, `jpg`, `jp2`; null without a file), `width_px`, `height_px` (null without a file), `scan` (true for the picture of a scanned page) |

Table cells hold the exact text of the file; text over several lines in one cell is joined
with a space. A table that continues on the next page with the same columns is one block;
the header row repeated on the new page is not in `rows`.

## Links

Web links of the file (links to another page of the same file are left out), in page order.

| Key | Type | What |
|---|---|---|
| `uri` | string | Where the link goes |
| `page`, `bbox` | int, number[4] | Where it is |
| `text` | string | The words under the link; `""` when it is on a picture or empty space |
| `section` | string or null | Key of the section it is in |
| `block` | string or null | Id of the block it is in (`p3.b6`) |

## Form fields

The fields of a fillable PDF form (AcroForm), in the order of the form. Their values are
read from the form, so they are found even when they are not drawn as text.

| Key | Type | What |
|---|---|---|
| `name` | string | Full field name, parts joined with `.` |
| `type` | string | `text`, `checkbox`, `radio`, `choice`, `signature` or `button` |
| `value` | string or null | The text or choice (several joined with `; `); for boxes the state (`Yes`, `Off`, ...); `signed` for a signed signature field |
| `checked` | bool or null | Check boxes and radio buttons only |
| `page`, `bbox` | int, number[4], or null | Where the field is |
| `section` | string or null | Key of the section it is in |

## Attachments

| Key | Type | What |
|---|---|---|
| `name` | string | File name as stored in the PDF |
| `kind` | string | Extension, lower case (`pdf`, `msg`, `docx`, ...) |
| `file` | string | Where it was saved (`attachments/1_name.pdf`) |
| `size_bytes`, `sha256` | int, string | |
| `page` | int or null | Page of the paperclip; null for a file of the whole PDF |
| `description` | string | |
| `status` | string | `parsed`, `not_parsed` (only PDF is parsed in this version) or `failed` |
| `document` | object or null | For a parsed PDF: its own document, same format (pictures under `attachments/1_name.pdf.parts/`) |
| `note` | string or null | Why it was not parsed |

## Versioning

Adding a key keeps version 1. Renaming or removing a key, or changing what a value means,
makes version 2 (`kct.evidence-structure/2`, a new file here).
