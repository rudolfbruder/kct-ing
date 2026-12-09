# Suggestion: packages for reading Word, Excel and email evidence

Status: suggestion, not decided. Needs ING's answer on what may be installed on the ING machine.

## Why

Today Word, Excel and email evidence is converted for the AI (`app/Domain/Evidence/Services/`:
`docx_converter`, `excel_converter`, `msg_converter`). Each has a pure Python fallback for the
ING machine (`docx_builtin.py`, `xlsx_builtin.py`, `msg_builtin.py`, `ole.py`), and uses a
package when it is installed.

The next step is a parser per type behind `EvidenceInputParser`, giving the same JSON as the
PDF parser (`docs/contracts/evidence_structure.v1.md`). These formats store their structure
(headings as styles, real tables, cells, mail headers), so they parse more reliably than PDF.
A package reads them more completely and is better tested than our fallbacks.

## Word (.docx)

| Package | Licence | Pure Python | In requirements | What it gives |
|---|---|---|---|---|
| **python-docx** | MIT | No: needs **lxml** (BSD, native code, ready wheels) | Yes | Paragraphs with style names (Heading 1, List Bullet), tables, cells, pictures, headers and footers, document properties |
| **docx2python** | MIT | No: needs lxml | No | Also footnotes, comments, nested tables, text boxes; the text with its place in the document |
| **mammoth** | BSD-2 | Yes (needs cobble, BSD-2) | No | Word to clean HTML: headings, lists, tables, links by meaning, not by look |
| **LibreOffice** (program) | MPL | Not a Python package | Optional | Word to PDF (the look of the page); already used when installed |

Without a package (today): `docx_builtin.py` reads the XML with the standard library: text,
headings, bold/italic, lists, tables, pictures. Missing or weak: comments, tracked changes,
text boxes, footnotes, nested tables, fields.

Old `.doc` files (Word 97-2003) need LibreOffice; no Python package reads them well.

## Excel (.xlsx, .xls)

| Package | Licence | Pure Python | In requirements | What it gives |
|---|---|---|---|---|
| **openpyxl** | MIT | Yes (needs et_xmlfile, MIT) | Yes | Every cell with value and formula, merged cells, hidden rows/columns/sheets, fills and fonts, comments, conditional formatting rules, data validation |
| **xlrd** | BSD | Yes | No | Old `.xls` files only (Excel 97-2003) |
| **python-calamine** | MIT | No: Rust, ready wheels | No | Fast reading of values from `.xlsx`, `.xls`, `.xlsb`, `.ods`; no formatting |
| **LibreOffice** (program) | MPL | Not a Python package | Optional | Excel to PDF (charts, colours from conditional formatting) |

Without a package (today): `xlsx_builtin.py` reads values, shared strings, merged cells,
hidden rows/columns/sheets, fills, fonts and comments. Missing or weak: conditional formatting
(only flagged), formulas never calculated by Excel, `.xls`, `.xlsb`.

## Email (.msg, .eml)

| Package | Licence | Pure Python | In requirements | What it gives |
|---|---|---|---|---|
| **extract-msg** | **GPL-3.0** | Mostly (needs olefile BSD, compressed-rtf MIT, RTFDE LGPL-3, beautifulsoup4 MIT, and others) | Yes | Outlook `.msg`: headers, plain/HTML/RTF body, attachments, attached emails, inline images |
| **olefile** | BSD | Yes | No (comes with extract-msg) | Only the container of `.msg` files; the rest is our code |
| **email** (standard library) | PSF | Yes, nothing to install | Built in | `.eml` files: headers, body parts, attachments |
| **beautifulsoup4** | MIT | Yes | No | HTML mail bodies into clean text, lists and tables |

Without a package (today): `msg_builtin.py` with `ole.py` reads `.msg` files: headers, body
(plain and HTML), attachments, attached emails. Missing or weak: bodies stored only as RTF,
some encodings.

**Licence note:** extract-msg is GPL-3.0. Using it inside ING may be fine, but some legal
teams do not allow GPL in internal tools. If it is not allowed, keep our own `.msg` reader
(`msg_builtin.py`) and add only `olefile` (BSD).

## What to ask ING

Can these be installed on the ING machine (from PyPI or ING's internal package mirror)?

| Package | Licence | Native code | Priority |
|---|---|---|---|
| python-docx + lxml | MIT + BSD | lxml (ready wheels) | High |
| openpyxl + et_xmlfile | MIT | No | High |
| extract-msg (and its dependencies) | **GPL-3.0** (one dependency LGPL-3) | No | High, if GPL is allowed |
| olefile | BSD | No | Instead of extract-msg if GPL is not allowed |
| beautifulsoup4 | MIT | No | Medium |
| xlrd | BSD | No | Low: only if old `.xls` evidence exists |
| docx2python or mammoth | MIT / BSD-2 | docx2python: lxml; mammoth: no | Low: only if comments, text boxes or footnotes matter |
| LibreOffice (program) | MPL | Yes | Medium: for the look of Word and Excel pages, and old `.doc` |

Questions for the meeting:

1. Is there an internal package mirror (Artifactory, Nexus) we must use, and who approves a
   new package?
2. Is GPL-3.0 allowed for internal tools (extract-msg)?
3. Are packages with native code allowed (lxml)?
4. Do the evidence files include old formats: `.doc`, `.xls`?
5. Can LibreOffice be installed on the machine where KCT runs?
