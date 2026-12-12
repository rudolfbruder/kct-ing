# Proposal

## Why

Evidence is not only PDF. Approvals and confirmations arrive as Outlook emails (mostly `.msg`,
some `.eml`), often with attachments and with emails forwarded inside emails; procedures and
sign-offs arrive as Word (`.docx`). Today KCT parses PDFs only, and only PDFs embedded in PDFs:
everything else is invisible to the effectiveness check. Excel evidence (next change) also
contains embedded emails and documents, so a common way to parse attachments of any type must
exist first.

## What Changes

- **Attachments of any type are parsed, two levels deep**, by the parser of their type: an
  email in a Word file (level 1), the PDF and pictures attached to that email (level 2). Files
  inside level 2 are saved and listed, not opened. Each attachment records where it was found
  (`location`), its chain (`path`), a plain sentence on its origin (`source`) and its parsed
  content inline (`document`).
- **Evidence map per case**: a query that lists every evidence file and, under it, every
  attachment with where it was found and whether it was read, as data and as text for the
  assessment agent. The citation format `<file> › <attachment id> › <block id>` is fixed here
  for the later check. Unknown, encrypted or too deep files are saved and marked
  `parsed: false` with a reason; they never fail the parent.
- **One schema for PDF, Word and email**, `kct.evidence-structure/3`: the same blocks as today
  (heading, paragraph, table, image) in `parts`. A PDF has one part per page, a Word file a
  body part (plus header and footer parts), an email a body part plus an `email` object with
  sender, recipients, dates, subject and ids. Excel keeps its own schema (next change).
- **Email parser** for `.msg` and `.eml`: header fields, body (HTML turned into blocks: headings,
  paragraphs, tables, inline pictures), attachments, including emails attached to emails.
- **Word parser** for `.docx`: headings, paragraphs, lists, tables, pictures, text boxes,
  comments, content controls (checkbox, dropdown, date) as `field` blocks, embedded files.
- **Pictures** of every level get a `sha256`, so the image analysis (separate change) analyses
  each one once, whatever file it came from.
- **Locators for the assessment**: every block, table row and cell, email header field and
  nested file gets an address (`EV-12.xlsx › a1.a1 › p2.b4.r3.c2`) and a label for people
  (`page 2, table "Changes", row 3, column "Status"`). A text view shows the evidence with the
  address in front of every unit, for the assessment agent to read and cite. A resolver checks
  an address and a quote and returns `verified`, `not_found` or `unresolvable` with the exact
  place (box on the page, cell, block). No AI.
- File types are detected from the content, not only the extension.
- The bucket listing, the parsing agent and notebook 01 accept `.msg`, `.eml` and `.docx`.
- **JSON contract:** `kct.evidence-structure/2` becomes `/3`: `pages` become `parts` (with
  `kind: page | body | header | footer`), an optional `email` object, a `field` block type, and
  the shared attachment shape (`location`, `parsed`, `reason`, `document`). **BigQuery:** still one row per top-level file with the nested documents inside its JSON,
  plus summary columns for people and queries (migration 008, see below).
- **Summary columns in `evidences`** (user request 2026-12-12): `domain`, `kind`, `file_name`,
  `size_bytes`, `title`, `sender`, `sent_at`, `part_count`, `table_count`, `image_count`,
  `field_count`, `warning_count`, `has_attachments`, `attachment_count`, `attachment_kinds`,
  `not_parsed_count`, `schema`. Counted by code from the JSON; rows written before stay empty.
- **New packages** (all to be approved by the bank):
  | Package | Licence | Native code | For |
  |---|---|---|---|
  | `python-docx` | MIT | via `lxml` (BSD, wheels) | Word |
  | `extract-msg` | **GPL-3.0** (allowed by the user) | no | `.msg`, and fake `.msg` files for tests |
  | `olefile` | BSD | no | OLE wrappers of embedded files (already a dependency of extract-msg) |
  | `filetype` | MIT | no | file type from content |
- Out of scope: Excel (next change), old `.doc`/`.xls`, AI on pictures (image analysis
  change), splitting quoted email threads into separate messages.

## Capabilities

### New Capabilities
- `evidence-nested-attachments`: finding, parsing and recording attachments of any type, at any depth.
- `evidence-parse-results` (modified): Word and email accepted; summary of each parsed file.
- `evidence-locators`: addresses, labels, the text view with addresses, resolving citations.
- `evidence-email-parsing`: `.msg` and `.eml` to `kct.evidence-structure/3`.
- `evidence-word-parsing`: `.docx` to `kct.evidence-structure/3`.

### Modified Capabilities
- `evidence-pdf-parsing`: output moves to contract `/3` (`parts`, shared attachment shape).

## Impact

- Code: `app/Domain/Evidence/Parsers/{Email,Word}/`, a type detector, the attachment loop in
  `ParseEvidence`, `EvidenceParsers` registrations, factories for fake `.msg`, `.eml`, `.docx`.
- Docs: `docs/contracts/evidence_structure.v3.*` (v2 kept for reference).
- Agents and notebooks list the new types without code changes beyond the registry.
