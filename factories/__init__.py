"""Fake evidence files for demos and tests (Laravel: database/factories).

    from factories import DocxFactory, ExcelFactory, MsgFactory

    DocxFactory().create(folder)        Word document with a table and a screenshot
    DocxAttachmentsFactory().create(folder)  Word document with Excel, PDF, email and Word embedded in it
    ExcelFactory(rows=100).create(folder)  ING-style workbook: 4 sheets, colors, comments, hidden parts
    MsgFactory().create(folder)         Outlook email thread with Word, Excel, images and a forwarded email attached
    PdfFactory(pages=120).create(folder)  long PDF, for trying out splitting
    ControlFolderFactory().create(root)   a whole control folder in the SharePoint structure
    BenchCaseFactory().seed(kct)        a bench case with desired results, and its evidence

make() returns the file as bytes instead of writing it.
"""
from factories.bench_case_factory import BenchCaseFactory
from factories.control_folder_factory import ControlFolderFactory
from factories.docx_attachments_factory import DocxAttachmentsFactory
from factories.docx_factory import DocxFactory
from factories.excel_factory import ExcelFactory
from factories.msg_factory import MsgFactory
from factories.pdf_factory import PdfFactory
from factories.structured_pdf_factory import StructuredPdfFactory

__all__ = ["BenchCaseFactory", "ControlFolderFactory", "DocxAttachmentsFactory", "DocxFactory", "ExcelFactory", "MsgFactory", "PdfFactory",
           "StructuredPdfFactory"]
