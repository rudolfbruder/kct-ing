# Suggestion: a package for reading PDFs

Status: suggestion, not decided. Needs ING's answer on what may be installed on the ING machine.

## Why

The evidence parser (`app/Domain/Evidence/Parsers/Pdf/`) is pure Python because nothing can be
installed on the ING machine. It has two layers:

1. **Reading** (`app/Support/Pdf/pdf_lite.py`, `pdf_layout.py`): every letter with its position,
   font and size; lines and borders; pictures; bookmarks, links, form fields, attachments.
2. **Rules** (`Steps/`): headings, lists, tables, paragraphs, sections from what layer 1 read.

A package helps most in layer 1. Real PDFs break readers in many small ways that we cannot
test well without real files:

- **Font encodings**: text in some fonts (CID/Type0 fonts with ToUnicode maps, unusual
  encodings) can come out wrong or empty.
- **Broken or unusual files**: damaged xref tables, object streams, incremental updates,
  encrypted PDFs (also "no password, but print-protected").
- **Letter widths**: wrong widths move the gaps between words, which splits words or columns
  wrongly and hurts the table rules.
- **Rotated pages, Type3 fonts, unusual drawing commands.**

A mature package has years of fixes for exactly these cases.

## Packages for reading PDFs (local, no cloud)

| Package | Licence | What it would replace | Gain |
|---|---|---|---|
| **pdfminer.six** | MIT | `pdf_lite` + `pdf_layout`: letters with position, font, size; lines; pictures | Robust text and fonts. Python code, but needs cryptography (native). Big gain in robustness |
| **pdfplumber** | MIT | Same, on top of pdfminer; also has table finding (borders and spacing) and words/lines | Same robustness; its tables can be compared with ours. **Not pure Python**: needs pypdfium2 (Google's PDFium, native), Pillow (native) and, through pdfminer.six, cryptography (native) |
| **pypdf** | BSD | Only reading the file: objects, bookmarks, form fields, attachments, links | Good for metadata, forms and attachments. Weak on text positions |
| **PyMuPDF** | AGPL | Everything; very fast, best text quality | **Licence**: a bank needs a commercial licence. Avoid unless ING has one |
| **Docling** | MIT | The whole parser (a layout model decides headings, tables, ...) | Best structure, but a large install (PyTorch, model weights). Not just a reading package |

## What a package does not fix

- **Scanned pages**: no text without OCR (Tesseract, PaddleOCR, Google Document AI, Docling).
- **Headings that look like body text** (same size and weight, only underlined or coloured):
  a rule problem, not a reading problem. Only a layout model (Docling, Document AI) helps.
- **Text in two columns side by side** is read as a table: also a rule problem.

## Recommendation: pdfplumber (with pdfminer.six)

- MIT licence, maintained (0.11.11, November 2026), no open advisories (checked 2026-12-08).
  But since version 0.11 it is **not pure Python**: it needs pypdfium2 (Google's PDFium),
  Pillow and cryptography, all with native code (ready wheels). If ING allows only pure
  Python, use **pdfminer.six** alone (it still needs cryptography) or keep our own reader.
- It replaces only the reading layer. The steps (headings, lists, tables, sections) and the
  JSON (`docs/contracts/evidence_structure.v1.md`) stay the same.
- How: a `PdfplumberLayoutReader` that gives the same `DocumentLayout` as `pdf_layout.py`.
  When pdfplumber is installed it is used; otherwise the pure Python reader. The same tests
  run on both, and both must give the same JSON for the fake PDFs from `factories/`.
- Then compare both readers on real evidence on the ING machine (only the layout of problem
  files is reported back, never their content).

## Question for ING

May `pdfplumber` be installed on the ING machine, with its dependencies `pdfminer.six`,
`pypdfium2`, `Pillow`, `cryptography` and `charset-normalizer` (all MIT, BSD or Apache;
pypdfium2, Pillow and cryptography contain native code)?

## Maintenance and security (checked 2026-12-08, PyPI and OSV)

| Package | Latest release | Open advisories on latest | Note |
|---|---|---|---|
| pdfplumber | 0.11.11, 2026-11-21 | 0 | Releases a few times a year |
| pdfminer.six | 20260107, 2026-01-07 | 0 | Had a code execution bug through crafted PDFs (pickle in CMap loading), fixed in older releases; slower release pace |
| pypdfium2 | 5.15.2, 2026-11-09 | 0 | Wraps Google's PDFium (the PDF engine of Chrome) |
| Pillow | 13.0.0, 2026-10-16 | 0 | Many advisories over the years (image formats); keep it updated |
| cryptography | 51.0.1, 2026-12-04 | 0 | Keep it updated |
| pypdf | 7.3.1, 2026-12-08 | 0 | Very active; many past advisories (mostly endless loops and memory use on crafted PDFs) |
| reportlab | 5.1.3, 2026-12-01 | 0 | Past code execution bugs in its markup parser (only when it renders untrusted markup) |

Evidence PDFs come from inside ING but are still untrusted input for a parser: pin versions,
update them regularly, and check advisories (for example `pip-audit`) before each release.
