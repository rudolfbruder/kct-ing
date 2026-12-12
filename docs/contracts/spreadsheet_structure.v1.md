# Spreadsheet structure, version 1 (`kct.spreadsheet-structure/1`)

One Excel workbook (`.xlsx`, `.xlsm`) as JSON, made without AI: the same file always gives the
same JSON. Excel evidence is mostly forms laid out on a grid, so the JSON keeps every filled
cell with its place and its look, and guesses nothing (no "label" or "value" fields). The JSON
Schema is `spreadsheet_structure.v1.json`, generated from `SpreadsheetDocumentData`.

## The header

The same keys and meaning as in `kct.evidence-structure/3`, so every evidence file is handled
alike:

| Key | What |
|---|---|
| `schema` | `kct.spreadsheet-structure/1` |
| `kind` | `spreadsheet` |
| `file`, `sha256`, `size_bytes` | The workbook |
| `title` | The workbook's title property, else the first heading of the first visible sheet |
| `metadata` | Author, last modified by, created, modified, when set |
| `attachments` | Files embedded in the sheets, parsed inline (see evidence_structure.v3.md, "Attachments"); `location` has `sheet` and `anchor` |
| `warnings` | For example: a formula was never calculated; the macros of an `.xlsm` were not read |

## Sheets

`sheets`, in workbook order: `name`, `index` (1 = first), `state` (`visible`, `hidden`,
`very_hidden`; hidden sheets are parsed like the others), `used_range` (`A1:F20`), `merged`
(ranges), `hidden_rows`, `hidden_columns`, `conditional_formats` (the rules as text; the
colours they give are not worked out), and `blocks` in reading order (top row, then left
column). Block ids are `s<sheet index>.b<n>`.

| `type` | Keys | What |
|---|---|---|
| `heading` | `ref`, `text`, `merged` | A row whose only filled cell is bold, or merged over 3 or more columns, at most 100 characters |
| `grid` | `range`, `cells` | Filled cells close together, cut off by an empty row: a form, labels and values |
| `table` | `name`, `range`, `header_row`, `columns`, `row_count`, `rows`, `rows_file` | An Excel table (Insert > Table), or an area of more than 200 rows. `rows` holds the first 20 data rows (`row`: the Excel row number, `cells`: shown text per column); when there are more, every data row is in `rows_file` (`tables/s3.b1.jsonl`, one `{"row", "cells"}` per line) |
| `image` | `file`, `sha256`, `format`, `width`, `height`, `anchor`, `alt_text`, `in_cell`, `readable`, `icon`, `cropped` | A picture as stored in the file, at full size (not a render of the sheet). `readable` is false for EMF and WMF. `icon` marks the icon of an embedded file |
| `textbox` | `text`, `anchor` | A text box or a shape with text |
| `field` | `control`, `label`, `value`, `checked`, `ref` | A checkbox (`checked`) or a cell with a dropdown (`value`) |

A cell of a grid:

| Key | What |
|---|---|
| `ref` | `C11` |
| `text` | As Excel shows it: `31.03.2026`, `25%`, `1,250.00` |
| `value` | Typed: a number, `true`/`false`, a date as `2026-03-31`; null for a formula that was never calculated |
| `number_format` | Only when `text` could not be made from it |
| `formula` | `=C9-7` |
| `merged` | `C3:F3`, on the top-left cell |
| `bold`, `fill`, `color`, `comment` (`author`, `text`), `link` | Only when set; colours as `#RRGGBB` |

## Coverage

`coverage`: `cells` (filled cells), `captured` (filled cells in a block), `images`,
`unreadable_images`, `in_cell_images`, `embedded_files`, `charts` (counted, not read),
`hidden_sheets`, `not_understood` (parts of the file the parser did not read). Run over many
workbooks, it shows where the parser falls short without anyone opening a file.

## Pointing at evidence

A cell is cited as `<evidence file> › <sheet>!<cell>`: `EV-12.xlsx › Review!C11`; a range as
`Review!A3:E3`; a sheet name with spaces in quotes, as in Excel: `'Access list'!B7`. In a file
inside another file: `EV-14.docx › a1 › Users!B7`. Block ids (`s1.b6`) can be cited too, for
pictures and text boxes. Rows that are only in `rows_file` can be cited and are checked.

## What it does not do (yet)

- Old `.xls` files (Excel 97) are not read.
- Colours from conditional formatting are not worked out (the rules are listed).
- Charts are counted, not read; pivot tables are read as their cells.
- Shown text is made for the common number formats (dates, times, percent, decimals,
  thousands); for others `text` is the plain value and `number_format` is kept.
- Pictures are not described: the image analysis does that, by `sha256`.

## Versions

Adding a key keeps version 1. Renaming or removing a key, or changing what a value means, is
version 2.
