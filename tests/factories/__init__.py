"""Factories for fake evidence files (Laravel: model factories). Fake data only, never real evidence.

    EmlFactory().make()      an email as .eml bytes
    MsgFactory().make()      the same kind of email as Outlook .msg bytes
    DocxFactory().make()     a Word document as .docx bytes
    XlsxFactory().make()     an Excel workbook as .xlsx bytes
"""
from tests.factories.docx_factory import DocxFactory
from tests.factories.eml_factory import EmlFactory
from tests.factories.fake_email import Attachment, FakeEmail
from tests.factories.msg_factory import MsgFactory
from tests.factories.xlsx_factory import XlsxFactory

__all__ = ["Attachment", "DocxFactory", "EmlFactory", "FakeEmail", "MsgFactory", "XlsxFactory"]
