"""DrawingStep: pictures, text boxes and charts placed on a sheet, and pictures placed in cells.

Pictures are taken from inside the file at their stored size, never rendered from the sheet:
a screenshot pasted into Excel is read at its full resolution, however small it is shown.

    xl/worksheets/sheet1.xml --drawing--> xl/drawings/drawing1.xml
        <xdr:twoCellAnchor> <from/> <to/>  <xdr:pic>  r:embed --> xl/media/image1.png   a picture
                                           <xdr:sp> <xdr:txBody>                        a text box
                                           <xdr:graphicFrame> ... chart                  a chart (counted)
        <xdr:grpSp> groups the above; they are read one by one.

A picture in a cell (Excel 365) is a cell with vm="n"; xl/metadata.xml and xl/richData/ lead to
its picture in xl/media/.
"""
from __future__ import annotations

from typing import Dict, Optional

from app.Domain.Evidence.Data.spreadsheet_document import TextBoxBlockData
from app.Domain.Evidence.Parsers.Spreadsheet.sheet_context import SheetContext, anchor_of, cell_ref
from app.Domain.Evidence.Parsers.Spreadsheet.workbook_package import (WorkbookPackage, children, descendants, first,
                                                                     relationship_id, text_of)

ANCHORS = ("twoCellAnchor", "oneCellAnchor", "absoluteAnchor")
IMAGE_KEY = "_rvRel:LocalImageIdentifier"


class DrawingStep:
    def read(self, context: SheetContext) -> None:
        self._in_cell_pictures(context)
        for rel_type, drawing in context.package.related(context.part).values():
            if rel_type.endswith("/drawing") and context.package.has(drawing):
                self._drawing(context, drawing)

    # --- Pictures, text boxes and charts on the sheet ---

    def _drawing(self, context: SheetContext, drawing: str) -> None:
        root = context.package.xml(drawing)
        related = context.package.related(drawing)
        for anchor in root:
            if anchor.xpath("local-name()") not in ANCHORS:
                continue
            position, cells = anchor_of(anchor)
            self._shapes(context, anchor, position or (1, 1), cells, related)

    def _shapes(self, context: SheetContext, parent, position, cells, related) -> None:
        for shape in parent:
            name = shape.xpath("local-name()")
            if name == "grpSp":                              # a group: every shape in it, at the group's place
                self._shapes(context, shape, position, cells, related)
            elif name == "pic":
                self._picture(context, shape, position, cells, related)
            elif name == "sp":
                self._text_box(context, shape, position, cells)
            elif name == "graphicFrame":
                self._frame(context, shape)

    @staticmethod
    def _picture(context: SheetContext, shape, position, cells, related) -> None:
        blip = first(shape, "blip")
        embed = relationship_id(blip, "embed") if blip is not None else None
        rel_type, target = related.get(embed, ("", ""))
        if not target or not context.package.has(target):
            context.tally.not_read(f"{context.name}: a picture whose file is missing in the workbook")
            return
        description = first(shape, "cNvPr")
        alt_text = description.get("descr") if description is not None else None
        cropped = first(shape, "srcRect") is not None and bool(first(shape, "srcRect").attrib)
        block = context.picture(context.package.read(target), target.rsplit(".", 1)[-1], cells,
                                alt_text=alt_text, cropped=cropped)
        context.add(block, position)

    @staticmethod
    def _text_box(context: SheetContext, shape, position, cells) -> None:
        body = first(shape, "txBody")
        text = text_of(body) if body is not None else ""
        if text:                                             # shapes without text (lines, arrows) are left out
            context.add(TextBoxBlockData(id="", text=text, anchor=cells), position)

    @staticmethod
    def _frame(context: SheetContext, frame) -> None:
        if descendants(frame, "chart"):
            context.tally.charts += 1
            return
        context.tally.not_read(f"{context.name}: a drawing object that is not a picture, text box or chart")

    # --- Pictures in cells ---

    def _in_cell_pictures(self, context: SheetContext) -> None:
        cells_with_values = descendants(context.xml, "c")
        pictures = None
        for cell in cells_with_values:
            vm = cell.get("vm")
            if vm is None:
                continue
            if pictures is None:
                pictures = _RichPictures(context.package)
            data, extension = pictures.picture(int(vm))
            row, column = _position(cell.get("r"))
            if data is None:
                context.tally.not_read(f"{context.name}!{cell.get('r')}: a value Excel keeps outside the cell")
                continue
            context.cells.pop((row, column), None)           # its "#VALUE!" is only a stand-in for the picture
            context.all_cells.pop((row, column), None)
            context.tally.cells -= 1
            block = context.picture(data, extension, cell_ref(row, column), in_cell=True)
            context.add(block, (row, column))


class _RichPictures:
    """The pictures of the cells with vm="n", read once per workbook."""

    def __init__(self, package: WorkbookPackage) -> None:
        self.package = package
        self.rich_values = self._rich_value_of_vm()
        self.image_index = self._image_index_of_rich_value()
        self.images = self._image_parts()

    def picture(self, vm: int):
        rich_value = self.rich_values.get(vm, vm - 1)        # without metadata.xml: vm n is rich value n - 1
        index = self.image_index.get(rich_value)
        part = self.images[index] if index is not None and index < len(self.images) else None
        if part is None or not self.package.has(part):
            return None, ""
        return self.package.read(part), part.rsplit(".", 1)[-1]

    def _rich_value_of_vm(self) -> Dict[int, int]:
        """vm (from 1) -> rich value index, through valueMetadata and futureMetadata in xl/metadata.xml."""
        if not self.package.has("xl/metadata.xml"):
            return {}
        root = self.package.xml("xl/metadata.xml")
        future = [first(bk, "rvb") for name in descendants(root, "futureMetadata")
                  if name.get("name") == "XLRICHVALUE" for bk in children(name, "bk")]
        values = {}
        for vm, bk in enumerate(children(first(root, "valueMetadata"), "bk") if first(root, "valueMetadata") is not None
                                else [], start=1):
            record = first(bk, "rc")
            index = int(record.get("v", -1)) if record is not None else -1
            if 0 <= index < len(future) and future[index] is not None:
                values[vm] = int(future[index].get("i"))
        return values

    def _image_index_of_rich_value(self) -> Dict[int, Optional[int]]:
        """rich value index -> picture index, from the value at the position of LocalImageIdentifier."""
        if not self.package.has("xl/richData/rdrichvalue.xml"):
            return {}
        key_position = {}
        if self.package.has("xl/richData/rdrichvaluestructure.xml"):
            structures = descendants(self.package.xml("xl/richData/rdrichvaluestructure.xml"), "s")
            for number, structure in enumerate(structures):
                keys = [key.get("n") for key in children(structure, "k")]
                if IMAGE_KEY in keys:
                    key_position[number] = keys.index(IMAGE_KEY)
        indexes = {}
        for number, value in enumerate(descendants(self.package.xml("xl/richData/rdrichvalue.xml"), "rv")):
            position = key_position.get(int(value.get("s", -1)))
            values = children(value, "v")
            if position is not None and position < len(values):
                indexes[number] = int(values[position].text)
        return indexes

    def _image_parts(self) -> list:
        """The pictures in the order of xl/richData/richValueRel.xml."""
        part = "xl/richData/richValueRel.xml"
        if not self.package.has(part):
            return []
        related = self.package.related(part)
        return [related.get(relationship_id(rel), ("", ""))[1] for rel in children(self.package.xml(part), "rel")]


def _position(ref: str):
    from openpyxl.utils.cell import coordinate_from_string, column_index_from_string

    letters, row = coordinate_from_string(ref)
    return row, column_index_from_string(letters)
