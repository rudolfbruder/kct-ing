"""WordContext: what the steps share while one part of a Word document (body, header, footer) is read."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from app.Domain.Evidence.Contracts.html_block_reader import HtmlBlockReader
from app.Domain.Evidence.Data.structured_document import BlockData, CommentData, FoundAttachmentData
from app.Domain.Evidence.Services.ole_unwrapper import OleUnwrapper
from app.Domain.Evidence.Services.picture_blocks import PictureBlocks


@dataclass
class WordContext:
    part: object                       # the python-docx part being read: its relationships hold pictures and objects
    part_id: str                       # "body", "header", "footer"
    folder: str                        # output folder prefix of the document
    assets: Dict[str, bytes]           # shared by all parts: files to save next to the JSON
    found: List[FoundAttachmentData]   # shared by all parts: files found inside the document
    comments: Dict[str, CommentData]   # comment id -> comment; its block is filled in when it is met
    style_names: Dict[str, str]        # style id -> style name ("Heading1" -> "Heading 1")
    pictures: PictureBlocks
    unwrapper: OleUnwrapper
    html: HtmlBlockReader
    blocks: List[BlockData] = field(default_factory=list)
    picture_count: int = 0

    def add(self, block: BlockData) -> BlockData:
        """Add a block in reading order and give it (and its table rows) an id."""
        block.id = f"{self.part_id}.b{len(self.blocks) + 1}"
        if block.type == "table":
            for number, row in enumerate(block.rows):
                row.id = f"{block.id}.r{number}"
        self.blocks.append(block)
        return block

    def last_block_id(self) -> Optional[str]:
        """The id of the last block that is not an icon: what an embedded file sits after."""
        for block in reversed(self.blocks):
            if not (block.type == "image" and block.icon):
                return block.id
        return None

    def next_picture_file(self, extension: str) -> str:
        self.picture_count += 1
        return f"{self.folder}images/{self.part_id}_{self.picture_count}{extension}"
