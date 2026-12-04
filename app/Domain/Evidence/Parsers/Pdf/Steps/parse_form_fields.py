"""ParseFormFields: the fillable fields of a PDF form (AcroForm) and what was filled in.

Sign-off sheets are often PDF forms: the reviewer's name, the date, an "approved" box. The
values of such fields are not always drawn on the page as text, so they are read from the
form itself. Each field names the section it is in. Pages without a form give nothing.
"""
from __future__ import annotations

from app.Domain.Evidence.Data.structured_document import FormFieldData
from app.Domain.Evidence.Parsers.Pdf.pdf_parse_context import PdfParseContext, bbox


class ParseFormFields:
    def handle(self, context: PdfParseContext) -> None:
        for item in context.layout.form_fields:
            box = bbox(*item.box) if item.box else None
            section = context.section_at(item.page, item.box[1]) if item.page and item.box else None
            context.form_fields.append(FormFieldData(
                name=item.name, type=item.kind, value=item.value, checked=item.checked,
                page=item.page, bbox=box, section=section))
