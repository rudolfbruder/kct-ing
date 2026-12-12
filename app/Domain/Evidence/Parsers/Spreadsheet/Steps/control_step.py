"""ControlStep: answers given with form controls, not typed into cells.

- A checkbox (Developer > Insert > Check Box): its state is in xl/ctrlProps/ctrlPropN.xml,
  its place in the sheet's <controls>. The label is the text to its left on the same row.
- A cell with a dropdown list (Data > Data Validation > List): its chosen value. The cell is a
  field block, not part of a grid, so the assessment sees it is a choice from a list.
"""
from __future__ import annotations

from openpyxl.worksheet.cell_range import MultiCellRange

from app.Domain.Evidence.Data.spreadsheet_document import SheetFieldBlockData
from app.Domain.Evidence.Enums import FieldControl
from app.Domain.Evidence.Parsers.Spreadsheet.sheet_context import SheetContext, anchor_of, cell_ref
from app.Domain.Evidence.Parsers.Spreadsheet.workbook_package import descendants, first, relationship_id


class ControlStep:
    def read(self, context: SheetContext) -> None:
        self._checkboxes(context)
        self._dropdowns(context)

    @staticmethod
    def _checkboxes(context: SheetContext) -> None:
        related = context.package.related(context.part)
        for control in descendants(context.xml, "control"):
            _, part = related.get(relationship_id(control), ("", ""))
            if not part or not context.package.has(part):
                continue
            properties = context.package.xml(part)
            kind = (properties.get("objectType") or "").lower()
            position, _ = anchor_of(control)
            position = position or (1, 1)
            if kind != "checkbox":
                context.tally.not_read(f"{context.name}: a form control of type {kind or 'unknown'}")
                continue
            label = context.label_left_of(position) or control.get("name") or "Checkbox"
            checked = (properties.get("checked") or "").lower() in ("checked", "1", "true")
            context.add(SheetFieldBlockData(id="", control=FieldControl.CHECKBOX, label=label, checked=checked,
                                            ref=cell_ref(*position)), position)

    @staticmethod
    def _dropdowns(context: SheetContext) -> None:
        validations = getattr(context.values.data_validations, "dataValidation", [])
        for validation in validations:
            if validation.type != "list":
                continue
            for cell_range in MultiCellRange(str(validation.sqref)).ranges:
                for row, column in cell_range.cells:
                    cell = context.take((row, column))
                    if cell is None:                       # an empty answer cell: nothing chosen, nothing to show
                        continue
                    label = context.label_left_of((row, column)) or cell.ref
                    context.add(SheetFieldBlockData(id="", control=FieldControl.DROPDOWN, label=label,
                                                    value=cell.text, ref=cell.ref), (row, column))
