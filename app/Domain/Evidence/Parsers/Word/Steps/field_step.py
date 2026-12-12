"""FieldStep: a content control (checkbox, dropdown, date, text) as a field block.

    <w:sdt><w:sdtPr><w:alias w:val="Result"/><w:dropDownList>...</w:dropDownList></w:sdtPr>
           <w:sdtContent>...Effective...</w:sdtContent></w:sdt>      -> field "Result": "Effective"
"""
from __future__ import annotations

from typing import Optional

from app.Domain.Evidence.Data.structured_document import FieldBlockData
from app.Domain.Evidence.Enums import FieldControl
from app.Domain.Evidence.Parsers.Word.word_xml import attribute, find, text_of


class FieldStep:
    def is_form_control(self, sdt) -> bool:
        """A form control has a value to read; other content controls only wrap ordinary text."""
        return self._control(sdt) is not None

    def read(self, sdt, label_in_front: str = "") -> Optional[FieldBlockData]:
        control = self._control(sdt)
        if control is None:
            return None

        properties = find(sdt, "./w:sdtPr")
        label = (attribute(find(properties, "./w:alias"), "w:val") or attribute(find(properties, "./w:tag"), "w:val")
                 or label_in_front.rstrip(" :") or "field")
        content = find(sdt, "./w:sdtContent")
        shown = text_of(content) if content is not None else ""

        if control == FieldControl.CHECKBOX:
            checked = attribute(find(properties, "./w14:checkbox/w14:checked"), "w14:val") in ("1", "true")
            return FieldBlockData(id="", control=control, label=label, checked=checked)
        if control == FieldControl.DATE:
            full_date = attribute(find(properties, "./w:date"), "w:fullDate")
            return FieldBlockData(id="", control=control, label=label, value=(full_date or "")[:10] or shown or None)
        return FieldBlockData(id="", control=control, label=label, value=shown or None)

    @staticmethod
    def _control(sdt) -> Optional[FieldControl]:
        properties = find(sdt, "./w:sdtPr")
        if properties is None:
            return None
        if find(properties, "./w14:checkbox") is not None:
            return FieldControl.CHECKBOX
        if find(properties, "./w:dropDownList | ./w:comboBox") is not None:
            return FieldControl.DROPDOWN
        if find(properties, "./w:date") is not None:
            return FieldControl.DATE
        if find(properties, "./w:text") is not None:
            return FieldControl.TEXT
        return None
