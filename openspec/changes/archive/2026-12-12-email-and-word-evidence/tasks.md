# Tasks

## 1. Check the packages on fake files

- [x] 1.1 Install `python-docx`, `extract-msg`, `olefile`, `filetype`; pin them in `requirements.txt` with licence comments (extract-msg: GPL-3.0, allowed)
- [x] 1.2 Factories in `tests/factories/`: `EmlFactory` (standard library), `DocxFactory` (python-docx: headings, table with merged cells, picture, checkbox, comment, embedded file), `MsgFactory` (HTML body, inline picture, PDF attachment, attached email); fake data only
- [x] 1.3 Verify extract-msg on the fake `.msg`: header fields, HTML body, inline picture, attachment bytes, attached email; write down anything missing in design.md

## 2. Enums, DTOs, contract v3

- [x] 2.1 `Enums/`: `EvidenceKind`, `PartKind`, `BlockType`, `FieldControl`, `AttachmentLocationKind`, `NotParsedReason`; unit tests for values and labels
- [x] 2.2 DTOs for `kct.evidence-structure/3` (`DocumentData`, `PartData`, blocks incl. `FieldBlockData`, `EmailHeaderData`, `AttachmentData`, `AttachmentLocationData`, `FoundAttachmentData`); `docs/contracts/evidence_structure.v3.md` and the generated `.json`; contract test like the v2 one
- [x] 2.3 PDF parser writes v3 (`parts`, ids unchanged) and returns found attachments instead of nesting; existing PDF tests pass with the new shape

## 3. Attachments

- [x] 3.1 `FileTypeDetector` contract + `ContentFileTypeDetector` (filetype, Office content types, OLE root entries, extension fallback); unit tests incl. a wrong extension
- [x] 3.2 `AttachmentResolver`: parse found attachments by kind, recursively; depth and size limits (settings), sha256 loop guard, `parsed: false` + reason; feature tests for each reason
- [x] 3.3 `ParseEvidence` uses the resolver; files of all levels in one `attachments/` folder; `path` and `source` on each attachment; feature test Word > email > PDF, and level 3 not opened
- [x] 3.4 `EvidenceMapData` and `EvidenceQueries.evidence_map(domain, case_id)` with `text()`; feature test of the tree and the not-parsed reasons

## 4. Email parser

- [x] 4.1 `EmailEvidenceInputParser` with `.eml` (standard library) and `.msg` (extract-msg) readers behind one header/body/attachments shape
- [x] 4.2 `HtmlToBlocks` service (html.parser): headings, paragraphs, tables, `cid:` pictures; plain text to paragraphs; `body.html` saved
- [x] 4.3 Encrypted, signed, RTF-only: warnings or `parsed: false`; feature tests per spec scenario

## 5. Word parser

- [x] 5.1 `WordEvidenceInputParser` with steps: headings/paragraphs/lists, tables (merged cells), pictures, text boxes, header/footer parts
- [x] 5.2 Fields (`w:sdt` checkbox, dropdown, date) and comments (python-docx's XML; defusedxml not needed)
- [x] 5.3 `OleUnwrapper` service and embedded files in Word: every form of design 4b (Office file as is, OLE package, Acrobat `CONTENTS`, old Office storage, linked file, altChunk) as found attachments with their block; icon pictures marked; `DocxFactory` makes one of each; unit tests per form
- [x] 5.4 Feature tests per spec scenario

## 6. Summary in BigQuery

- [x] 6.1 `DocumentSummaryData` and `DocumentSummariser` (counts over all attachment levels, kinds, title, sender); unit tests on the PDF, Word and email fakes
- [x] 6.2 `ParseResultData.summary`; memory and BigQuery repositories store it; migration `008_add_evidence_summary_columns.sql`; tests incl. the row written to BigQuery
- [x] 6.3 The agent's `case_status` and notebook 02 show kind, title and attachment counts

## 7. Locators

- [x] 7.1 Table rows as objects with ids (`r0` header, cells `c1…`) in contract v3, for PDF, Word and email tables; contract test
- [x] 7.2 `LocatorData` (parse and print the address grammar), `CitationStatus`, `CitationCheckData`; unit tests incl. nested addresses and bad input
- [x] 7.3 `LocatorLabels`: labels for blocks, rows, cells, email fields, per format; unit tests per spec scenario
- [x] 7.4 `EvidenceTextRenderer` contract + `AnchoredTextRenderer` (attachments with id, name, source; not parsed with reason); feature test on the Word > email > PDF fake
- [x] 7.5 `QuoteNormaliser` and `EvidenceQueries.resolve(ref, quote)`: verified, not_found, unresolvable, with label, source and place (PDF box, block); feature tests per spec scenario

## 8. Wiring and docs

- [x] 8.1 Register parsers, detector and resolver in the provider; `queries.files()`, the agent and notebook 01 list `.msg`, `.eml`, `.docx`; notebook 01 parses a fake email
- [x] 8.2 README, AGENTS.md, `.ai/guidelines/architecture.md` (Enums, the code-structure table), `.ai/guidelines/evidence-structure.md` (v3, attachments, locators); `deployment-manuals/02-email-and-word.md`
- [x] 8.3 `python -m unittest discover tests` and `python scripts/run_notebooks.py` pass; `openspec validate --all --strict`
