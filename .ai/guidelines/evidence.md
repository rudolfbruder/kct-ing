# Evidence: upload, conversion, splitting

Code: `app/Domain/Evidence/`. The converters are on `kct.evidence` (`docx_converter`,
`excel_converter`, `msg_converter`); the bench's `EvidenceService` on
`KCT_BENCH_EVIDENCES_ROOT` is `kct.bench.cases.evidences`. Parsing evidence into structured
JSON is in `evidence-structure.md`.

## EvidenceService (`Services/evidence_service.py`)

```python
case = kct.bench.cases.evidence("KC-0472")   # the service, in one case's folder
case.store([UploadedFile(...)])              # same name replaces the file (UploadCaseEvidence does this)
case.units()                                 # one EvidenceUnit per uploaded file, converted
case.parts()                                 # units split into parts that fit the model
```

- Allowed uploads: `EVIDENCE_SUFFIXES` in `units.py` (`.docx .xlsx .xlsm .msg .pdf` images
  `.txt .csv`). Files are found recursively; paths are relative to the case folder.
- Converted files are written next to the evidence and are never evidence themselves
  (`is_output`): `x.pdf` next to `x.docx`, `x.xlsx.md`, `x.msg.md`, `*_images/`,
  `*.msg_attachments/`.

## What the AI gets per type

| Type | Converter | Sent as |
|---|---|---|
| PDF | none | the PDF |
| Word | `DocxConverter`: `libreoffice` when installed (exact layout), else `python` (python-docx + reportlab), else `builtin` (no package) | PDF |
| Excel | `ExcelConverter` | Markdown text with Excel row numbers and column letters, colours and comments in braces, plus pictures |
| Outlook `.msg` | `MsgConverter` | Markdown text (header, body, earlier emails of the thread), attachments converted by type; one unit with its attachments |
| Images | none | the image |

Excel: leave the conversion as it is unless asked.

## Splitting (`evidence_splitter.py`)

- PDF over `KCT_PDF_MAX_PAGES` (50) or `KCT_PDF_MAX_MB` (20): page ranges with
  `KCT_PDF_OVERLAP_PAGES` (2) repeated at each cut. Titles keep the real page numbers:
  `"EV-05.pdf (pages 49-98 of 120)"`. Anything that reads pages must use the title's range.
- Excel text: by sheet, then by row blocks, header repeated.
- Email: the email text goes with every part.
- A part is also cut at `KCT_EVIDENCE_MAX_TOKENS` (300,000, estimated).

## Bucket (work in progress)

`app/Domain/Evidence/Services/bucket.py` (`BucketConverter`): one folder per document with
the document as PDF and everything inside it (embedded files, attachments) as PDF or picture,
numbered (`03.01_...`), with `manifest.json`. Builtin engines without packages:
`docx_builtin.py`, `msg_builtin.py`, `xlsx_builtin.py`, `app/Support/Pdf/simple_pdf.py`,
`ole.py`. Not yet used by the bench; its app was removed, the code and its tests stay.

## Without packages (the ING machine)

The ING machine has no python-docx, pypdf or Pillow, and nothing can be installed. Every path
that runs there must work without them:

- PDFs: `app/Support/Pdf/pdf_lite.py` (standard library only) reads pages and text and copies
  page ranges. Get the classes with `pdf_classes()`: pypdf when installed, else pdf_lite. Never
  `from pypdf import ...` directly in a service.
- Word to PDF: the `builtin` engine (`docx_builtin.py`, `simple_pdf.py`).
- Fake Word evidence: `factories/docx_lite.py` (`docx_document()`, `docx_cm()`); pictures from
  `factories/images.py` fall back to `plain_png()` without Pillow; fake PDFs (`PdfFactory`, the
  test plan) fall back to `simple_pdf.py` without reportlab.
- `tests/Feature/test_without_packages.py` hides the packages and runs the work, a whole bench run
  included. Add to it when a new path reads PDFs or writes Word files.

## Rules

- No LibreOffice on the ING machine: everything must work without it (LibreOffice is only a
  better engine when present).
- A broken file never stops the others; it is reported with the reason.
- Never write into a source folder that may be OneDrive-synced (it uploads to SharePoint).
- Fake evidence only from `factories/`, names ending `_SAMPLE`.
