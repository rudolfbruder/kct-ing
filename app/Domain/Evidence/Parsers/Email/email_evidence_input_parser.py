"""EmailEvidenceInputParser: an Outlook (.msg) or internet (.eml) email as StructuredDocumentData. No AI.

    parsed = EmailEvidenceInputParser().parse(data, "EV-21.msg")
    parsed.document.email           sender, To, Cc, dates, subject, ...
    parsed.document.parts[0]        the body ("body"): headings, paragraphs, lists, tables, pictures
    parsed.assets                   body.html and the pictures shown in the body
    parsed.found                    the attachments, attached emails included; ParseEvidence parses them

The two formats are read by their own EmailReader (EmlReader, MsgReader) into the same
EmailContentData; from there on an email is an email. Pictures shown in the body (<img
src="cid:...">) are image blocks where they appear; every other file is an attachment.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Dict, List, Tuple

from app.Domain.Evidence.Contracts.email_reader import EmailReader
from app.Domain.Evidence.Contracts.evidence_input_parser import EvidenceInputParser
from app.Domain.Evidence.Contracts.html_block_reader import HtmlBlockReader
from app.Domain.Evidence.Data.email_content import EmailContentData, EmailFileData
from app.Domain.Evidence.Data.structured_document import (
    AttachmentLocationData, BlockData, FoundAttachmentData, ImageBlockData, LinkData, ParsedEvidenceData, PartData,
    StructuredDocumentData, TextBlockData)
from app.Domain.Evidence.Enums import AttachmentLocationKind, EvidenceKind, PartKind
from app.Domain.Evidence.Parsers.Email.eml_reader import EmlReader
from app.Domain.Evidence.Parsers.Email.msg_reader import MsgReader
from app.Domain.Evidence.Services.heading_sections import HeadingSections
from app.Domain.Evidence.Services.html_to_blocks import HtmlToBlocks
from app.Domain.Evidence.Services.picture_blocks import PictureBlocks

OLE_SIGNATURE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"      # an Outlook .msg is an OLE file
BODY = "body"


class EmailEvidenceInputParser(EvidenceInputParser):
    kind = EvidenceKind.EMAIL
    extensions = (".msg", ".eml")

    def __init__(self, msg_reader: EmailReader = None, eml_reader: EmailReader = None,
                 html: HtmlBlockReader = None, pictures: PictureBlocks = None, sections: HeadingSections = None) -> None:
        self.msg_reader = msg_reader or MsgReader()
        self.eml_reader = eml_reader or EmlReader()
        self.html = html or HtmlToBlocks()
        self.pictures = pictures or PictureBlocks()
        self.sections = sections or HeadingSections()

    def parse(self, data: bytes, file_name: str, folder: str = "") -> ParsedEvidenceData:
        name = Path(file_name).name
        reader = self.msg_reader if data.startswith(OLE_SIGNATURE) else self.eml_reader
        content = reader.read(data, name)

        assets: Dict[str, bytes] = {}
        inline, attachments = self._split_files(content)
        pictures = self._inline_pictures(inline, folder, assets)
        blocks, links = self._body(content, pictures, folder, assets)

        for number, block in enumerate(blocks, 1):
            block.id = f"{BODY}.b{number}"
            if block.type == "table":
                for row_number, row in enumerate(block.rows):
                    row.id = f"{block.id}.r{row_number}"

        part = PartData(id=BODY, kind=PartKind.BODY, blocks=blocks, links=links)
        sections_from, sections = self.sections.build([part])
        document = StructuredDocumentData(
            kind=EvidenceKind.EMAIL,
            file=name,
            sha256=hashlib.sha256(data).hexdigest(),
            size_bytes=len(data),
            title=content.header.subject or None,
            metadata={},
            email=content.header,
            sections_from=sections_from,
            sections=sections,
            parts=[part],
            warnings=content.warnings,
        )
        return ParsedEvidenceData(document=document, assets=assets, found=self._found(attachments))

    @staticmethod
    def _split_files(content: EmailContentData) -> Tuple[List[EmailFileData], List[EmailFileData]]:
        """Pictures the HTML body shows (by Content-ID), and the real attachments."""
        html = (content.html or "").lower()
        inline, attachments = [], []
        for file in content.files:
            if file.content_id and f"cid:{file.content_id.lower()}" in html:
                inline.append(file)
            else:
                attachments.append(file)
        return inline, attachments

    def _inline_pictures(self, inline: List[EmailFileData], folder: str, assets: Dict[str, bytes]) -> Dict[str, ImageBlockData]:
        pictures = {}
        for number, file in enumerate(inline, 1):
            path = f"{folder}images/{BODY}_{number}{Path(file.name).suffix.lower() or '.png'}"
            assets[path] = file.data
            pictures[file.content_id.lower()] = self.pictures.block(file.data, path)
        return pictures

    def _body(self, content: EmailContentData, pictures: Dict[str, ImageBlockData], folder: str,
              assets: Dict[str, bytes]) -> Tuple[List[BlockData], List[LinkData]]:
        # The HTML body is the one people saw; the plain text is used only when there is no HTML.
        if content.html:
            assets[f"{folder}body.html"] = content.html.encode("utf-8")
            return self.html.read(content.html, pictures)
        return _text_blocks(content.text or ""), []

    @staticmethod
    def _found(attachments: List[EmailFileData]) -> List[FoundAttachmentData]:
        return [FoundAttachmentData(name=file.name, data=file.data,
                                    location=AttachmentLocationData(kind=AttachmentLocationKind.EMAIL_ATTACHMENT,
                                                                    index=index))
                for index, file in enumerate(attachments, 1)]


def _text_blocks(text: str) -> List[BlockData]:
    """A plain-text body: paragraphs are split by empty lines; lines starting with "- " or "* " are list items."""
    blocks: List[BlockData] = []
    for chunk in text.replace("\r\n", "\n").split("\n\n"):
        lines = [line.rstrip() for line in chunk.strip("\n").split("\n") if line.strip()]
        if not lines:
            continue
        if all(line.lstrip().startswith(("- ", "* ")) for line in lines):
            blocks += [TextBlockData(id="", type="list_item", text=line.lstrip()[2:].strip(), level=1) for line in lines]
            continue
        blocks.append(TextBlockData(id="", type="paragraph", text="\n".join(line.strip() for line in lines)))
    return blocks
