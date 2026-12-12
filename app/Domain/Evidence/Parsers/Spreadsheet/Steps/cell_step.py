"""CellStep: every filled cell of a sheet, with its shown text, typed value, formula and look."""
from __future__ import annotations

from typing import Optional

from app.Domain.Evidence.Data.spreadsheet_document import CellCommentData, CellData
from app.Domain.Evidence.Parsers.Spreadsheet.cell_text import CellText
from app.Domain.Evidence.Parsers.Spreadsheet.sheet_context import SheetContext, cell_ref

DEFAULT_COLOURS = {"000000", "FFFFFF"}         # black text and white fill are not worth a mention


class CellStep:
    def __init__(self, text: CellText) -> None:
        self.text = text

    def read(self, context: SheetContext) -> None:
        merged = {(rng.min_row, rng.min_col): rng.coord for rng in context.values.merged_cells.ranges}
        not_calculated = []

        # openpyxl keeps only the cells that exist in the file in `_cells`. Walking it is much
        # faster than iter_rows() on a sheet whose formatting reaches row 1 048 576.
        for position, source in sorted(context.values._cells.items()):
            formula = _formula(context.formulas._cells.get(position))
            if source.value in (None, "") and formula is None:
                continue
            cell = self._cell(source, formula, merged.get(position))
            context.cells[position] = cell
            context.all_cells[position] = cell
            if formula is not None and source.value is None:
                not_calculated.append(cell.ref)

        context.tally.cells += len(context.cells)
        if not_calculated:
            context.warnings.append(f"{context.name}: formulas never calculated, no saved value: "
                                    f"{', '.join(not_calculated)}")

    def _cell(self, source, formula: Optional[str], merged: Optional[str]) -> CellData:
        text, known = self.text.shown(source.value, source.number_format)
        comment = source.comment
        return CellData(
            ref=cell_ref(source.row, source.column),
            text=text,
            value=self.text.typed(source.value, source.number_format),
            number_format=None if known else source.number_format,
            formula=formula,
            merged=merged,
            bold=True if source.font is not None and source.font.b else None,
            fill=_fill(source),
            color=_font_colour(source),
            comment=CellCommentData(author=comment.author or "", text=comment.text.strip()) if comment else None,
            link=source.hyperlink.target if source.hyperlink is not None and source.hyperlink.target else None,
        )


def _formula(source) -> Optional[str]:
    """The formula of a cell of the formulas sheet; array formulas give their text."""
    if source is None or source.data_type != "f":
        return None
    value = source.value
    text = getattr(value, "text", value)
    return str(text) if text else None


def _fill(source) -> Optional[str]:
    fill = source.fill
    if fill is None or fill.fill_type != "solid":
        return None
    return _rgb(fill.fgColor)


def _font_colour(source) -> Optional[str]:
    return _rgb(source.font.color) if source.font is not None else None


def _rgb(colour) -> Optional[str]:
    """"#FF0000" for a plain colour; None for theme colours (they depend on the file's theme) and defaults."""
    if colour is None or colour.type != "rgb" or not isinstance(colour.rgb, str):
        return None
    rgb = colour.rgb[-6:].upper()
    return None if rgb in DEFAULT_COLOURS else f"#{rgb}"
