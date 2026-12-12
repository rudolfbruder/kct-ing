"""WordEvidenceInputParser: a Word document (.docx) as StructuredDocumentData. No AI.

    parsed = WordEvidenceInputParser().parse(data, "EV-14.docx")
    parsed.document.parts           "body", and "header" / "footer" when the document has them
    parsed.document.comments        comments with the id of the block they are on
    parsed.found                    files embedded in or linked from the document

python-docx opens the file; the body is read element by element, in reading order:
    a paragraph      TextStep (heading, list item, paragraph), then its content controls
                     (FieldStep), pictures (PictureStep), text boxes and embedded objects (ObjectStep)
    a table          TableStep
    a content control around paragraphs: its form value (FieldStep) or the paragraphs inside
    an imported part (altChunk): HTML is read as blocks in place; any other file is found
Word has no fixed pages, so blocks have no box.
"""
from __future__ import annotations

import hashlib
import io
import zipfile
from pathlib import Path
from typing import Dict, List

import docx
from docx.opc.exceptions import PackageNotFoundError

from app.Domain.Evidence.Contracts.evidence_input_parser import EvidenceInputParser
from app.Domain.Evidence.Contracts.html_block_reader import HtmlBlockReader
from app.Domain.Evidence.Data.structured_document import (
    AttachmentLocationData, CommentData, FoundAttachmentData, ParsedEvidenceData, PartData, StructuredDocumentData,
    TextBlockData)
from app.Domain.Evidence.Enums import AttachmentLocationKind, EvidenceKind, PartKind
from app.Domain.Evidence.Exceptions import InvalidEvidenceError
from app.Domain.Evidence.Parsers.Word.Steps.field_step import FieldStep
from app.Domain.Evidence.Parsers.Word.Steps.object_step import ObjectStep
from app.Domain.Evidence.Parsers.Word.Steps.picture_step import PictureStep
from app.Domain.Evidence.Parsers.Word.Steps.table_step import TableStep
from app.Domain.Evidence.Parsers.Word.Steps.text_step import TextStep
from app.Domain.Evidence.Parsers.Word.word_context import WordContext
from app.Domain.Evidence.Parsers.Word.word_xml import ALT_CHUNK, P, R_ID, SDT, TBL, attribute, find, find_all, text_of
from app.Domain.Evidence.Services.heading_sections import HeadingSections
from app.Domain.Evidence.Services.html_to_blocks import HtmlToBlocks
from app.Domain.Evidence.Services.ole_unwrapper import OleUnwrapper
from app.Domain.Evidence.Services.picture_blocks import PictureBlocks


class WordEvidenceInputParser(EvidenceInputParser):
    kind = EvidenceKind.WORD
    extensions = (".docx", ".docm")

    def __init__(self, html: HtmlBlockReader = None, pictures: PictureBlocks = None,
                 unwrapper: OleUnwrapper = None, sections: HeadingSections = None) -> None:
        self.html = html or HtmlToBlocks()
        self.pictures = pictures or PictureBlocks()
        self.unwrapper = unwrapper or OleUnwrapper()
        self.sections = sections or HeadingSections()
        self.text, self.table, self.field = TextStep(), TableStep(), FieldStep()
        self.picture, self.object = PictureStep(), ObjectStep()

    def parse(self, data: bytes, file_name: str, folder: str = "") -> ParsedEvidenceData:
        name = Path(file_name).name
        try:
            document = docx.Document(io.BytesIO(data))
        except (PackageNotFoundError, zipfile.BadZipFile, KeyError, ValueError) as exc:
            raise InvalidEvidenceError(f"{name}: not a readable Word document ({exc})") from exc

        assets: Dict[str, bytes] = {}
        found: List[FoundAttachmentData] = []
        comments = {str(c.comment_id): CommentData(author=c.author or "", text=c.text.strip(), block=None)
                    for c in document.comments}
        style_names = {style.style_id: style.name for style in document.styles}

        def context(part, part_id: str) -> WordContext:
            return WordContext(part=part, part_id=part_id, folder=folder, assets=assets, found=found,
                               comments=comments, style_names=style_names, pictures=self.pictures,
                               unwrapper=self.unwrapper, html=self.html)

        body = context(document.part, "body")
        self._elements(list(document.element.body.iterchildren()), body)
        parts = [PartData(id="body", kind=PartKind.BODY, blocks=body.blocks)]
        parts += self._header_and_footer(document, context)

        sections_from, sections = self.sections.build(parts)
        properties = document.core_properties
        title = properties.title or next((b.text for b in body.blocks if b.type == "heading"), None)
        result = StructuredDocumentData(
            kind=EvidenceKind.WORD,
            file=name,
            sha256=hashlib.sha256(data).hexdigest(),
            size_bytes=len(data),
            title=title,
            metadata=_metadata(properties),
            sections_from=sections_from,
            sections=sections,
            parts=parts,
            comments=list(comments.values()),
        )
        return ParsedEvidenceData(document=result, assets=assets, found=found)

    # --- the body, element by element --------------------------------------------------

    def _elements(self, elements: list, context: WordContext) -> None:
        for element in elements:
            if element.tag == P:
                self._paragraph(element, context)
            elif element.tag == TBL:
                context.add(self.table.read(element))
            elif element.tag == SDT:
                self._block_control(element, context)
            elif element.tag == ALT_CHUNK:
                self._imported_part(element, context)

    def _paragraph(self, paragraph, context: WordContext) -> None:
        style_id = attribute(find(paragraph, "./w:pPr/w:pStyle"), "w:val")
        style_name = context.style_names.get(style_id, "") if style_id else ""
        text_block = self.text.read(paragraph, style_name)

        # "Result: [dropdown]": the words in front of a control are its label, not a paragraph of their own.
        fields = [self.field.read(sdt, label_in_front=text_of(paragraph)) for sdt in find_all(paragraph, "./w:sdt")]
        fields = [f for f in fields if f is not None]
        if text_block is not None and not (fields and _is_only_a_label(text_block.text, fields[0].label)):
            context.add(text_block)
        for field in fields:
            context.add(field)

        self._comments_on(paragraph, context)
        for block in self.picture.read(paragraph, context):
            context.add(block)
        for box in find_all(paragraph, ".//w:txbxContent/w:p"):
            text = text_of(box)
            if text:
                context.add(TextBlockData(id="", type="paragraph", text=text))
        for icon in self.object.read(paragraph, context):
            context.add(icon)

    def _block_control(self, sdt, context: WordContext) -> None:
        # A content control around whole paragraphs: a form value, or only a wrapper around text.
        if self.field.is_form_control(sdt):
            context.add(self.field.read(sdt))
            return
        content = find(sdt, "./w:sdtContent")
        if content is not None:
            self._elements(list(content.iterchildren()), context)

    def _imported_part(self, chunk, context: WordContext) -> None:
        part = context.part.related_parts.get(chunk.get(R_ID))
        if part is None:
            return
        if "html" in part.content_type:
            blocks, _ = self.html.read(part.blob.decode("utf-8", errors="replace"), {})
            for block in blocks:
                context.add(block)
            return
        location = AttachmentLocationData(kind=AttachmentLocationKind.WORD_IMPORTED, index=len(context.found) + 1,
                                          block=context.last_block_id())
        context.found.append(FoundAttachmentData(name=Path(str(part.partname)).name, data=part.blob, location=location))

    @staticmethod
    def _comments_on(paragraph, context: WordContext) -> None:
        # A comment belongs to the block of the paragraph where its range starts.
        for start in find_all(paragraph, ".//w:commentRangeStart | .//w:commentReference"):
            comment = context.comments.get(str(attribute(start, "w:id")))
            if comment is not None and comment.block is None:
                comment.block = context.last_block_id()

    def _header_and_footer(self, document, context) -> List[PartData]:
        """The running header and footer, once each (the same text in every section is read once)."""
        parts = []
        for part_id, kind in (("header", PartKind.HEADER), ("footer", PartKind.FOOTER)):
            reader = None
            seen = set()
            for section in document.sections:
                story = getattr(section, part_id)
                if story.is_linked_to_previous and seen:
                    continue
                if reader is None:
                    reader = context(story.part, part_id)
                element = story._element
                if id(element) in seen:
                    continue
                seen.add(id(element))
                self._elements(list(element.iterchildren()), reader)
            if reader is not None and reader.blocks:
                parts.append(PartData(id=part_id, kind=kind, blocks=reader.blocks))
        return parts


def _is_only_a_label(text: str, label: str) -> bool:
    return text.rstrip(" :").strip().lower() == label.strip().lower()


def _metadata(properties) -> Dict[str, str]:
    values = {"title": properties.title, "author": properties.author, "subject": properties.subject,
              "last_modified_by": properties.last_modified_by,
              "created": properties.created.isoformat() if properties.created else None,
              "modified": properties.modified.isoformat() if properties.modified else None}
    return {key: str(value) for key, value in values.items() if value}
