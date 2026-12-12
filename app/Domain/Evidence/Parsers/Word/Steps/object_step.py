"""ObjectStep: a file embedded in or linked from a Word document (Insert > Object).

    <w:object>
      <v:shape><v:imagedata r:id="rId9"/></v:shape>                     the icon Word shows
      <o:OLEObject Type="Embed" ProgID="Package" r:id="rId8"/>         the file, in word/embeddings/
    </w:object>

The icon becomes an image block marked `icon`; the file is handed back as found, with the block
it sits after, so ParseEvidence can save and parse it.
"""
from __future__ import annotations

from pathlib import PureWindowsPath
from typing import List

from app.Domain.Evidence.Data.structured_document import (
    AttachmentLocationData, BlockData, FoundAttachmentData)
from app.Domain.Evidence.Enums import AttachmentLocationKind
from app.Domain.Evidence.Parsers.Word.Steps.picture_step import picture
from app.Domain.Evidence.Parsers.Word.word_context import WordContext
from app.Domain.Evidence.Parsers.Word.word_xml import R_ID, find, find_all


class ObjectStep:
    def read(self, paragraph, context: WordContext) -> List[BlockData]:
        """The icon blocks of the paragraph's objects; the files themselves go to context.found."""
        icons = []
        for item in find_all(paragraph, ".//w:object"):
            after = context.last_block_id()                    # taken before the icon is added
            image = find(item, ".//v:imagedata")
            if image is not None and image.get(R_ID):
                icon = picture(context, image.get(R_ID), icon=True)
                if icon is not None:
                    icons.append(icon)
            ole = find(item, ".//o:OLEObject")
            if ole is not None and ole.get(R_ID):
                self._file(ole, after, context)
        return icons

    @staticmethod
    def _file(ole, after_block, context: WordContext) -> None:
        relationship = context.part.rels.get(ole.get(R_ID))
        if relationship is None:
            return
        index = len(context.found) + 1

        if relationship.is_external or ole.get("Type") == "Link":
            target = relationship.target_ref.removeprefix("file:///")
            location = AttachmentLocationData(kind=AttachmentLocationKind.WORD_LINKED, index=index,
                                              block=after_block, target=target)
            context.found.append(FoundAttachmentData(name=PureWindowsPath(target).name or target, location=location))
            return

        part = relationship.target_part
        name, data = context.unwrapper.unwrap(part.blob, str(part.partname), ole.get("ProgID") or "")
        location = AttachmentLocationData(kind=AttachmentLocationKind.WORD_EMBEDDED, index=index, block=after_block)
        context.found.append(FoundAttachmentData(name=name, data=data, location=location))
