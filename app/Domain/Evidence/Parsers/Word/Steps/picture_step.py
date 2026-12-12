"""PictureStep: the pictures in a paragraph (DrawingML), saved next to the JSON as image blocks."""
from __future__ import annotations

from pathlib import PurePosixPath
from typing import List

from app.Domain.Evidence.Data.structured_document import ImageBlockData
from app.Domain.Evidence.Parsers.Word.word_context import WordContext
from app.Domain.Evidence.Parsers.Word.word_xml import R_EMBED, find, find_all


class PictureStep:
    def read(self, paragraph, context: WordContext) -> List[ImageBlockData]:
        blocks = []
        for drawing in find_all(paragraph, ".//w:drawing"):
            blip = find(drawing, ".//a:blip")
            if blip is None or not blip.get(R_EMBED):
                continue
            description = find(drawing, ".//wp:docPr")
            alt_text = description.get("descr") or description.get("title") if description is not None else None
            block = picture(context, blip.get(R_EMBED), alt_text=alt_text)
            if block is not None:
                blocks.append(block)
        return blocks


def picture(context: WordContext, relationship_id: str, alt_text=None, icon: bool = False):
    """The picture behind a relationship id, saved under images/; None when it is not in the file."""
    part = context.part.related_parts.get(relationship_id)
    if part is None:
        return None
    file = context.next_picture_file(PurePosixPath(str(part.partname)).suffix.lower())
    context.assets[file] = part.blob
    return context.pictures.block(part.blob, file, alt_text=alt_text, icon=icon)
