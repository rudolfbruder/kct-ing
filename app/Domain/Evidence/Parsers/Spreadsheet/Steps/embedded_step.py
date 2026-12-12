"""EmbeddedStep: files inserted into a sheet (Insert > Object), handed back to be parsed.

    <oleObject progId="Package" r:id="rId3">            the file, in xl/embeddings/
      <objectPr r:id="rId4"><anchor><from/><to/></anchor></objectPr>   its icon and place
    </oleObject>

The file is unwrapped from its OLE wrapper (OleUnwrapper) to its original name, and goes to
`found` with its sheet and cells; ParseEvidence saves and parses it like any attachment. The
icon becomes an image block marked `icon`. A linked file (only its path is in the workbook) is
listed, not read.
"""
from __future__ import annotations

from pathlib import PurePosixPath, PureWindowsPath

from app.Domain.Evidence.Data.structured_document import AttachmentLocationData, FoundAttachmentData
from app.Domain.Evidence.Enums import AttachmentLocationKind
from app.Domain.Evidence.Parsers.Spreadsheet.sheet_context import SheetContext, anchor_of
from app.Domain.Evidence.Services.ole_unwrapper import OleUnwrapper
from app.Domain.Evidence.Parsers.Spreadsheet.workbook_package import descendants, first, relationship_id


class EmbeddedStep:
    def __init__(self, unwrapper: OleUnwrapper) -> None:
        self.unwrapper = unwrapper

    def read(self, context: SheetContext) -> None:
        related = context.package.related(context.part)
        for item in descendants(context.xml, "oleObject"):
            properties = first(item, "objectPr")
            position, cells = anchor_of(properties) if properties is not None else (None, None)
            self._icon(context, properties, related, position, cells)
            self._file(context, item, related, cells)

    def _file(self, context: SheetContext, item, related, cells) -> None:
        index = len(context.found) + 1
        location = dict(kind=AttachmentLocationKind.SPREADSHEET_EMBEDDED, index=index, sheet=context.name,
                        anchor=cells)
        if item.get("link"):                                   # a linked file: only its path is in the workbook
            target = item.get("link")
            location["kind"] = AttachmentLocationKind.SPREADSHEET_LINKED
            context.found.append(FoundAttachmentData(name=PureWindowsPath(target).name or target,
                                                     location=AttachmentLocationData(**location, target=target)))
            return
        _, part = related.get(relationship_id(item), ("", ""))
        if not part or not context.package.has(part):
            context.tally.not_read(f"{context.name}: an embedded object whose file is missing in the workbook")
            return
        name, data = self.unwrapper.unwrap(context.package.read(part), part, item.get("progId") or "")
        context.tally.embedded_files += 1
        context.found.append(FoundAttachmentData(name=name, data=data, location=AttachmentLocationData(**location)))

    @staticmethod
    def _icon(context: SheetContext, properties, related, position, cells) -> None:
        if properties is None or position is None:
            return
        _, part = related.get(relationship_id(properties), ("", ""))
        if not part or not context.package.has(part):
            return
        icon = context.picture(context.package.read(part), PurePosixPath(part).suffix, cells, icon=True)
        context.add(icon, position)
