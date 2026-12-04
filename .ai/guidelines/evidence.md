# Evidence: upload, conversion, splitting

Code: `app/Domain/Evidence/`. Service: `kct.evidences` (assessment) and the bench's own
`EvidenceService` on `KCT_BENCH_EVIDENCES_ROOT`.

## EvidenceService

```python
case = kct.evidences.case("case-002")   # the same service, in one case's folder
case.store([UploadedFile(...)])         # same name replaces the file
case.units()                            # one EvidenceUnit per uploaded file, converted
case.parts()                            # units split into parts that fit the model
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

## Converter app and bucket (work in progress)

`KCT_Converter.ipynb`, `app/Domain/Evidence/Services/bucket.py`: one folder per document with the
document as PDF and everything inside it (embedded files, attachments) as PDF or picture,
numbered (`03.01_...`), with `manifest.json`. Builtin engines without packages:
`docx_builtin.py`, `msg_builtin.py`, `xlsx_builtin.py`, `simple_pdf.py`, `ole.py`. Not yet
used by the assessment or the bench.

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
- Still needs reportlab: the assessment's PDF report (`services/assessment/report.py`).
- `tests/test_without_packages.py` hides the packages and runs the work, a whole bench run
  included. Add to it when a new path reads PDFs or writes Word files.

## Rules

- No LibreOffice on the ING machine: everything must work without it (LibreOffice is only a
  better engine when present).
- A broken file never stops the others; it is reported with the reason.
- Never write into a source folder that may be OneDrive-synced (it uploads to SharePoint).
- Fake evidence only from `factories/`, names ending `_SAMPLE`.
