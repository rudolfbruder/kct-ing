# Design

## Context

- `ParseEvidence.execute(case_id, path)` (`app/Domain/Evidence/Actions/parse_evidence.py`)
  picks a parser with `EvidenceParsers.for_file(name)` (by extension), writes `structure.json`
  and the parser's `assets` next to the file, and saves one `ParseResultData` row.
- `PdfEvidenceInputParser` (`app/Domain/Evidence/Parsers/Pdf/pdf_evidence_input_parser.py`)
  nests embedded PDFs itself (`_nested()`); other embedded types are saved, not parsed.
- `EvidenceQueries.files()` lists only files a parser supports, so new parsers appear in the
  agent and notebooks once registered.
- Branch `feature/poc` holds earlier readers without packages (`services/evidences/msg_builtin.py`,
  `docx_builtin.py`, `ole.py`) and factories (`factories/msg_factory.py`, `docx_factory.py`);
  they are a reference for edge cases, not copied.

## Decisions

### 1. Parsers find attachments; the action parses them
`EvidenceInputParser.parse()` returns the document, its assets, and a list of
`FoundAttachmentData(name, data, location)`. It does not parse them. `ParseEvidence` parses each
attachment with `EvidenceParsers` (type from content, then extension), recursively, and puts
the child document into the parent's `attachments[i].document`. One loop for every type.
Rejected: each parser nesting by itself (today's PDF way): every parser would need every
other parser, and limits would differ.

Limits (settings): depth 2 (`KCT_MAX_ATTACHMENT_DEPTH`, user decision 2026-12-12): the
evidence file, its attachments (level 1), and their pictures and files (level 2). Level-2 files
are parsed; files inside them are saved and listed, not opened. 200 MB per file
(`KCT_MAX_ATTACHMENT_BYTES`). A file whose sha256 is already in the chain is not opened again.
Unknown type, encrypted, too deep, too big, or a parser error: saved, `parsed: false`,
`reason`, counted in `coverage`; the parent still succeeds.

### 2. Shared attachment shape
```json
{ "id": "a1.a2", "name": "CHG-881.pdf", "file": "attachments/a1.a2_CHG-881.pdf", "sha256": "…",
  "location": { "kind": "email_attachment", "index": 2 },
  "parsed": true, "reason": "", "document": { "schema": "kct.evidence-structure/3", "…": "…" } }
```
Each attachment also has `path` (file names from the evidence file down to it) and `source`,
one sentence built by code from the location and the parent's facts, for the assessment agent
and for people: "PDF 'CHG-881.pdf' attached to the email 'RE: CHG-881 remove jdoe' (M. Kral,
31.03.2026), which is embedded in EV-12_access_review.xlsx". `location.kind` per parent: `email_attachment` (index), `email_inline` (content id),
`pdf_embedded` (page, box or file list), `word_embedded` (block id), later `sheet_embedded`
(sheet, anchor, block). Files of all levels go to one flat `attachments/` folder next to the
top `structure.json`; ids show the chain. Inline always (user decision); sizes are measured
before any limit is added.

### 3. Email: extract-msg for `.msg`, the standard library for `.eml`
`.eml` is read with Python's `email` package (policy `default`), nothing to install.
`.msg` is read with `extract-msg` (GPL-3.0, allowed by the user on 2026-12-12): header fields,
plain and HTML bodies, inline pictures, attachments, and emails attached to emails (as
messages of their own, parsed like any attachment). It also writes the fake `.msg` files of the
tests (`MsgFactory`).
Checked on the fake `.msg` (task 1.3): extract-msg gives sender, To, Cc, the date, the
Message-ID, the plain and HTML bodies, each attachment's name, MIME type, Content-ID and bytes,
and an attached email as a message object that `exportBytes()` turns back into `.msg` bytes
(saved and parsed like any attachment). Two things to handle: dates come in the computer's
local time zone (we store them in UTC), and a body may exist only as RTF (`rtfBody`; see the
email spec).
Rejected: `python-oxmsg` (MIT): young (0.0.2) and it does not return emails attached to
emails, which would need our own OLE reading. Rejected: our own OLE/MAPI reader (as on
`feature/poc`): the hand-written code the team asked us not to maintain.

Email in the JSON: an `email` object (`from`, `to`, `cc`, `bcc`, `sent_at`, `received_at` in
UTC, `subject`, `message_id`, `in_reply_to`, `importance`) and one `body` part. An HTML body is
turned into blocks with the standard library's `html.parser` (h1–h6 as headings, p/div/br as
paragraphs, table as table, img with `cid:` as image); a plain text body becomes paragraphs.
The quoted thread stays in the body in version 1. The original HTML is saved as
`body.html` next to the JSON.

### 4. Word: python-docx plus a little XML, into the same blocks
`python-docx` gives paragraphs with styles (headings by `Heading N` style or outline level),
lists, tables, inline pictures, sections with headers and footers. What it does not cover is
read from the XML python-docx already parsed (its parser does not resolve entities, so `defusedxml` is not needed): content controls (`w:sdt`: checkbox, dropdown,
date), text boxes, comments, embedded objects (`word/embeddings/`, OLE wrappers unwrapped with
`olefile`). Word has no fixed pages: the body is one part (`kind: body`), headers and footers are parts
of their own; blocks get ids `body.b1, body.b2, …` in reading order. Content controls become
`field` blocks (`{"type": "field", "control": "checkbox", "checked": true, "label": "…"}`);
comments are attached to the block they point at.
Rejected: converting Word to PDF first (as on `feature/poc`): loses content controls and
comments, and adds a renderer to maintain.

### 4b. Files inside Word documents
Embedded files live in `word/embeddings/` and are linked from `document.xml` (`w:object`,
`v:shape`, `w:drawing`) through relationships, which gives the block they sit after. The
`OleUnwrapper` service (shared with Excel later) handles every form they come in:

| Stored as | Example | Result |
|---|---|---|
| Office file as is (`.docx`, `.xlsx`, `.pptx`) | a Word file dropped into Word | saved and parsed by its own parser (Excel once that change is in; until then `parsed: false`, reason `no parser`) |
| OLE package (`oleObjectN.bin` with an `Ole10Native` stream) | an email, PDF, ZIP or any file inserted with Insert > Object > From file | unwrapped with olefile to the original file and name, then parsed by its type |
| OLE with a `CONTENTS` stream (Acrobat object) | a PDF inserted as an Acrobat document | the PDF taken from the stream and parsed |
| OLE storage of an old Office file (`WordDocument`, `Workbook`) | a Word 97 `.doc` or Excel `.xls` object | saved as `.doc`/`.xls`, `parsed: false`, reason `old Office format` |
| Linked, not embedded (only a path) | `\\server\share\x.pdf` | no file: listed with the path, `parsed: false`, reason `linked file, not inside the document` |
| `altChunk` (imported HTML, RTF or `.docx` part) | rare | Word or HTML parsed; RTF saved, `parsed: false` |

The picture Word shows for an embedded object (an icon or a preview, often EMF) is marked
`icon: true` on the image block and skipped by the image analysis.

### 5. Type from content
`filetype` reads the first bytes; ZIP-based Office files are told apart by their content types
part (`word/document.xml`); OLE files (`.msg`) by their root entries. The extension is the
fallback. A `.pdf` that is really a `.msg` is parsed as an email, with a warning.

### 6. One schema for PDF, Word and email: `kct.evidence-structure/3`
The block types already in v2 (heading, paragraph, table, image) are enough for Word and email
bodies, so the three formats share one contract; consumers (agent, check, viewer) handle one
shape. Changes from v2: `pages` → `parts` with `kind` (`page` keeps `number`, `width`,
`height`; `body`, `header`, `footer` have none); block ids are `<part>.b<n>` (`p3.b2` stays the
same for PDFs); a new `field` block; an optional `email` object; the shared attachment shape.
The PDF parser stops nesting itself and returns `FoundAttachmentData`.
Rejected: a separate schema per format (as for Excel): Word and email have no structure the
blocks cannot hold, and one shape is simpler for every reader. Excel stays separate because
cells, sheets and formulas do not fit blocks.

### 7. Pictures
Every picture block, at every level, has `sha256`, `width`, `height`, `format` and its file.
The parser does not look inside pictures. The image analysis change analyses each `sha256`
once and links back by it.

### 8. Evidence map for the assessment
`EvidenceQueries.evidence_map(domain, case_id)` returns `EvidenceMapData`: every evidence file
of the case with its kind and size (pages, parts), and under it every attachment with id,
name, kind, where it was found, and `parsed` or the reason it was not. `EvidenceMapData.text()`
gives the indented tree for a prompt. The assessment (a later change) gets this map first, then
reads the documents it needs. Citations use `<evidence file> › <attachment id> › <block id>`
(`EV-12_access_review.xlsx › a1.a1 › p2.b4`); the later check resolves each one against the
JSON and verifies its quote. Nothing in this change uses AI.

### 9. Locators: the agent copies addresses, code checks them
Grammar: `<evidence file> [› <attachment id>] › <locator>`; locators are `<part>.b<n>` for
blocks (`p3.b2`, `body.b14`, `header.b1`), `.r<n>` for table rows (`r0` the header row) and
`.c<n>` for cells (from 1), and `email.<field>` for header fields. Excel adds `Sheet!A1` and
`Sheet!A1:B2` in its own change; picture text lines (`s1.b6.t3`) come with the image analysis.
Table rows become objects in contract v3 (`{"id": "p3.b5.r3", "cells": [...]}`) so the id is in
the JSON, not computed differently by each reader.

New pieces, all in `app/Domain/Evidence/`:
- `Data/locator.py`: `LocatorData` (file, attachment id, locator) with `parse(text)` and
  `__str__`; `CitationCheckData` (status, label, source, place).
- `Enums/citation_status.py`: `CitationStatus` (`verified`, `not_found`, `unresolvable`).
- `Contracts/evidence_text_renderer.py` + `Services/anchored_text_renderer.py`: the text view.
  One contract so the check can later try other views (for example HTML) on the bench.
- `Services/locator_labels.py`: labels from the document (page or heading path, table name from
  the heading above it or its first header cells, column from the header row).
- `Queries/evidence_queries.py`: `resolve(ref, quote) -> CitationCheckData`, loading the
  evidence file's JSON once per call chain.
- `Services/quote_normaliser.py`: white space, line breaks, typographic quotes and dashes, `|`
  between cells; no fuzzy matching in version 1 (a near miss is `not_found`, shown with the
  unit's text so a tester sees why).

Rejected: letting the model return page numbers or character offsets: models miscount; code
knows them exactly from the parser output. Rejected: line numbers inside paragraphs: PDF lines
depend on layout and Word has none; a paragraph plus a quote is precise enough, and the quote
check gives the exact place.

### 10. Summary columns in BigQuery
`Services/document_summariser.py` (`DocumentSummariser`) walks the document and its attachments
once and returns `DocumentSummaryData`; `ParseResultData` gains `summary`, and the BigQuery
repository writes its fields as columns next to `document`. Counting rules: attachments of all
levels; `attachment_kinds` distinct and sorted; pictures marked `icon` not counted; `title` is
the email subject, else the document title, else the first heading. Migration
`008_add_evidence_summary_columns.sql` adds the columns with `ALTER TABLE ... ADD COLUMN IF NOT
EXISTS` (all nullable), so old rows stay and read as empty. Rejected: a view that extracts the
values from the JSON with `JSON_VALUE`: counting across nested attachments in SQL is hard to
read and slow; the code already has the parsed document.

## Risks / Trade-offs

- [extract-msg is GPL-3.0] → allowed by the user for this internal tool; it is not
  distributed outside the bank.
- [Odd real emails (RTF-only bodies, signed or encrypted mails, `.p7m`)] → RTF-only bodies are
  saved as a file with a warning; signed or encrypted mails are `parsed: false` with a reason;
  the coverage report shows how often this happens at the bank.
- [Large nested JSON] → inline always for now; sizes measured with the coverage report.


## Migration Plan

Install the packages and run `./kct.sh migrate` (migration 008 adds the summary columns; it
only adds nullable columns, nothing is lost). Files parsed earlier keep their v2 JSON and empty
summary columns until parsed again.

## Open Questions

- Are `.p7m` / signed emails common in the evidence?

## Code structure (Laravel style, as in the eshop project)

The eshop project's domains (`app/Domain/<Area>/`) use Actions, Contracts, Data, Enums,
Services, Exceptions, Providers, a provider factory and pipelines. The Python equivalents:

| eshop (PHP) | KCT (Python) | In this change |
|---|---|---|
| `Contracts/` interfaces | `Contracts/`: `abc.ABC` with `@abstractmethod` | `EvidenceInputParser` (extended: returns found attachments), `FileTypeDetector`, `HtmlBlockReader` |
| `Data/` (spatie Data) | `Data/`: pydantic models, frozen, names end in `Data` | `DocumentData` (v3), `PartData`, block DTOs, `EmailHeaderData`, `AttachmentData`, `AttachmentLocationData`, `FoundAttachmentData`, `ParsedEvidenceData` |
| `Enums/` (backed enums with `label()`) | `Enums/`: `class X(str, Enum)` (Python 3.10 has no `StrEnum`), with `label()` where shown to people | `EvidenceKind` (pdf, email, word, spreadsheet, image, unknown), `PartKind`, `BlockType`, `FieldControl`, `AttachmentLocationKind`, `NotParsedReason` |
| `Services/` (logic) | `Services/`: plain classes, constructor injection | `ContentFileTypeDetector`, `AttachmentResolver` (the recursive loop, limits, loop guard), `HtmlToBlocks`, `OleUnwrapper` |
| Strategies, `AiProviderFactory` | one parser per kind implementing the contract; `EvidenceParsers` picks by `EvidenceKind` | `PdfEvidenceInputParser`, `EmailEvidenceInputParser` (`.msg` + `.eml` readers behind it), `WordEvidenceInputParser` |
| `PagePipeline/` steps | `Parsers/<Kind>/Steps/`: one class per step, run in order | Word: headings and paragraphs, tables, fields, comments, pictures, embedded; Email: header, body, inline pictures, attachments |
| `Actions/` | `Actions/`: one public `execute()` | `ParseEvidence` uses `AttachmentResolver` |
| `Exceptions/` | `Exceptions/__init__.py` | `EncryptedEvidence`, `AttachmentTooDeep` (internal, become `NotParsedReason`) |
| `Providers/` | `app/Providers/evidence_service_provider.py` | registers the three parsers, the detector and the resolver |
| model factories | `tests/factories/` | `EmlFactory`, `MsgFactory`, `DocxFactory` (fake data only) |

Rules: Actions and Services get their collaborators in `__init__`, never call `boot()`; DTOs
are passed between layers, never loose dicts; enums instead of string constants;
early returns. `.ai/guidelines/architecture.md` gains the `Enums/` folder and the table above.
