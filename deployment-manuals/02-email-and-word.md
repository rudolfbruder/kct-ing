# 02: Email and Word evidence, files inside files, addresses for the assessment

Adds parsing of Outlook `.msg`, `.eml` and Word `.docx` evidence, parses the files found inside
evidence (email attachments, files embedded in Word or PDF) two levels deep, stores a summary
of every parsed file as BigQuery columns, and gives every unit of evidence an address the
assessment can cite and code can check. The JSON goes from `kct.evidence-structure/2` to `/3`.

Needs manual 01 (the parsing agent) applied first.

Read `README.md` of this folder first (the token rules). Paths below are as in the ZIP
(`app/...`); map them to the ING layout (`src/...`) once, as the README says.

## Step 0: Unzip and install

```bash
Z=/tmp/kct-zip/kct-ing-<branch>         # the unzipped ZIP, one folder
pip install python-docx==1.2.0 extract-msg==0.58.2 olefile==0.47 filetype==1.2.0
```

`extract-msg` is GPL-3.0 (allowed for this internal tool) and pulls in `compressed-rtf`,
`ebcdic`, `red-black-tree-mod`, `RTFDE`, `tzlocal`, `beautifulsoup4`. All are pure Python.
Add the four lines with their comments from `$Z/requirements.txt` to the ING `requirements.txt`.

## Step 1: Find ING fixes in the files this change replaces

Three files are rewritten by this change. Before you replace them, see whether ING changed them
after manual 01 was applied, so the fixes can be put back:

```bash
git log --oneline -- <ING path of>/structured_document.py <ING path of>/pdf_evidence_input_parser.py <ING path of>/evidence_input_parser.py
```

If a commit after manual 01 touched them, show only that commit's diff for those files
(`git show <commit> -- <file>`), and after Step 2 apply the same fix to the new file by hand.
If there is none, nothing to do.

## Step 2: Copy (new files, or files this change rewrites)

Copy each with `cp`, then fix only the imports (`grep -n "^from\|^import"`).

| From the ZIP | What it is |
|---|---|
| `app/Domain/Evidence/Enums/` (whole folder) | `EvidenceKind`, `PartKind`, `BlockType`, `FieldControl`, `AttachmentLocationKind`, `NotParsedReason`, `CitationStatus` |
| `app/Domain/Evidence/Data/structured_document.py` | **replaces** the v2 DTOs: JSON v3 |
| `app/Domain/Evidence/Data/{email_content,evidence_map,document_summary,locator,citation_check}.py` | new DTOs |
| `app/Domain/Evidence/Contracts/evidence_input_parser.py` | **replaces**: `kind`, `extensions`, `parse()` returns `ParsedEvidenceData` |
| `app/Domain/Evidence/Contracts/{file_type_detector,email_reader,html_block_reader,evidence_text_renderer}.py` | new contracts |
| `app/Domain/Evidence/Parsers/Pdf/pdf_evidence_input_parser.py` | **replaces**: writes v3 (parts, row ids and boxes, picture sha256); no longer parses embedded files itself |
| `app/Domain/Evidence/Parsers/Email/` (whole folder) | the email parser, `.msg` and `.eml` readers |
| `app/Domain/Evidence/Parsers/Word/` (whole folder, with `Steps/`) | the Word parser |
| `app/Domain/Evidence/Services/{attachment_resolver,content_file_type_detector,ole_unwrapper,picture_blocks,heading_sections,html_to_blocks}.py` | files inside files, content detection, helpers |
| `app/Domain/Evidence/Services/{document_summariser,evidence_units,locator_labels,anchored_text_renderer,quote_normaliser,citation_resolver}.py` | summary columns and addresses |
| `app/Domain/Evidence/Services/evidence_parsers.py` | **replaces**: `for_kind()`, `supports()` |
| `app/Support/dates.py` | `utc_iso()` |
| `database/migrations/008_add_evidence_summary_columns.sql` | the summary columns (only adds columns) |
| `docs/contracts/evidence_structure.v3.md`, `.json` | the contract; keep v2 |
| `prompts/kct_parsing_agent.md` | **replaces**: the agent knows Word, email and `case_map` |
| `tests/factories/` (whole folder) | fake Word, `.msg`, `.eml` files for the tests |
| `tests/Unit/Domain/Evidence/{Data,Enums,Services}/`, `tests/Unit/Domain/Evidence/Parsers/{Email,Word}/` | unit tests |
| `tests/Feature/Evidence/{test_nested_attachments,test_word_with_nested_email,test_citations}.py` | feature tests |
| `tests/Unit/Domain/Evidence/Parsers/Pdf/test_pdf_evidence_input_parser.py`, `tests/Unit/Domain/Evidence/test_evidence_structure_contract.py` | **replace**: tests of v3 |

## Step 3: Change (add to the ING file, do not replace it)

Open the ZIP version and the ING version side by side only for the lines named here
(`grep -n`), and carry the change over.

1. **`Exceptions/__init__.py`**: add the class `InvalidLocator(ValueError)`.
2. **`app/Support/config.py`**: two settings, `max_attachment_depth` (`KCT_MAX_ATTACHMENT_DEPTH`,
   default 2) and `max_attachment_bytes` (`KCT_MAX_ATTACHMENT_BYTES`, default 209715200). Add
   both to `.env.example`.
3. **`Actions/parse_evidence.py`**: the constructor gets `detector`, `attachments`, `summariser`
   (see the ZIP's `__init__`); `execute()` checks `parsers.supports(name)`, detects the kind
   from the content, picks `parsers.for_kind(kind, name)`, then
   `self.attachments.resolve(parser.parse(data, name, folder))`, and adds
   `summary=self.summariser.summarise(parsed.document, path)` to the result. Copy the body of
   `execute()` from the ZIP and keep any ING fix around storage or logging.
4. **`Data/parse_result.py`**: add `summary: Optional[DocumentSummaryData] = None`.
5. **`Data/evidence_status.py`**: `ParsedFileData` and `FileStatusData` get `kind`, `title`,
   `attachment_count`, `not_parsed_count` (all `Optional`).
6. **`Services/bigquery_parse_result_repository.py`**: the constant `SUMMARY_COLUMNS`; `save()`
   puts the summary's fields as columns; `for_case()` selects them and filters
   `` `schema` = @schema ``; `parsed_files()` selects `kind, title, attachment_count,
   not_parsed_count`. Copy these three methods from the ZIP.
7. **`Services/memory_parse_result_repository.py`**: `parsed_files()` copies the four summary
   fields (`SUMMARY_FIELDS`).
8. **`Queries/evidence_queries.py`**: the constructor gets `renderer` and `citations`; add
   `evidence_map`, `evidence_text`, `resolve`, `_newest`; `_status` copies the summary fields.
9. **`app/Providers/evidence_service_provider.py`**: parsers
   `[PdfEvidenceInputParser(), WordEvidenceInputParser(), EmailEvidenceInputParser()]`,
   `ContentFileTypeDetector()`, `AttachmentResolver(...)`, `DocumentSummariser()`,
   `CitationResolver(EvidenceUnits(), LocatorLabels(), QuoteNormaliser())`,
   `AnchoredTextRenderer()`; pass them as in the ZIP.
10. **`Agents/parsing_agent_tools.py`**: `case_status` returns `kind`, `title`, `files_inside`,
    `not_readable_inside`; the new tool `case_map`; wording "files" instead of "PDFs"
    (`pdfs` becomes `files`, `pdf_link` becomes `file_link`). **`parsing_agent.py`**: add
    `tools.case_map` to `tools=[...]`.
11. **`app/Presentation/structure_viewer.py`**: `summary()` as in the ZIP (kind, parts for
    Word and email, icons not counted).
12. **Notebooks 01 and 02**: copy the cells from the ZIP only if ING did not change them;
    otherwise take over the fake files (`DocxFactory`, `MsgFactory`), `result.summary` and
    the `evidence_map` cell.
13. **Tests that change**: in `test_storage_drivers.py`, `test_bigquery_migrator.py`,
    `test_parse_evidence.py`, `test_api.py`, `test_structure_viewer.py`,
    `test_parsing_agent_tools.py`, take over the assertions from the ZIP (`grep -n` the
    names used above).

## Step 4: Check

```bash
python -m unittest discover tests 2>&1 | tail -3
python scripts/run_notebooks.py 2>&1 | tail -3
./kct.sh migrate --pretend | tail -25          # shows 008: ALTER TABLE ... ADD COLUMN IF NOT EXISTS
./kct.sh migrate                               # adds the summary columns
```

Then on the Workbench, with a real case:

```text
$ ./kct.sh agent
[user]: show cases of IAM
[user]: KC-0472
[agent]: ✅ EV-14.docx  word  "Access review"  files_inside: 3 ...
[user]: what is inside?
[agent]: (the tree from case_map)
```

In BigQuery: `SELECT file, kind, title, has_attachments, attachment_kinds, not_parsed_count
FROM <dataset>.evidences WHERE schema = 'kct.evidence-structure/3' LIMIT 20`.

Rows parsed before this change have no summary and are not read back by the code (it reads
only v3). Parse those cases again (`parse_case(..., only_new=False)` in the agent).

## Errors

| Error | Cause | Fix |
|---|---|---|
| `ModuleNotFoundError: docx` / `extract_msg` / `olefile` / `filetype` | Step 0 not done | `pip install` the four packages |
| `ImportError: cannot import name 'ParsedEvidence'` | an ING file still uses the old v2 name | it is `ParsedEvidenceData` now (`Data/structured_document.py`) |
| `TypeError: __init__() missing ... 'summariser'` | provider not updated | Step 3.9 |
| `TypeError: EvidenceQueries.__init__() missing ... 'renderer'` | provider not updated | Step 3.9 |
| `No such field: kind` from BigQuery | migration 008 did not run | `./kct.sh migrate` |
| a `.msg` gives `InvalidEvidenceError` | the file is damaged, or not an Outlook email | expected: the agent shows ❌ with the error |
| an email has only its header and a warning | the body is encrypted (S/MIME) | expected: KCT cannot read encrypted bodies |
| attachments show `not parsed: no parser` for `.xlsx` | Excel comes with manual 03 | expected until 03 is applied |
| contract test fails | DTOs changed at ING | regenerate the `.json` (command in `docs/contracts/README.md`) |
