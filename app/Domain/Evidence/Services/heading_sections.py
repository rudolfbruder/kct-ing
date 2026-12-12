"""HeadingSections: the sections of a document without pages, from its headings (Word, email).

    sections_from, sections = HeadingSections().build(parts)

Every heading in the body starts a section that holds the blocks up to the next heading (as for
PDFs). Blocks before the first heading are "front_matter". A running header or footer is a
section of its own. A document without headings gets one section per part ("body", "header", ...).
"""
from __future__ import annotations

from typing import Dict, List, Tuple

from app.Domain.Evidence.Data.structured_document import PartData, SectionData
from app.Domain.Evidence.Enums import PartKind
from app.Support.text import slug, unique

RUNNING = (PartKind.HEADER, PartKind.FOOTER)


class HeadingSections:
    def build(self, parts: List[PartData]) -> Tuple[str, Dict[str, SectionData]]:
        text_parts = [part for part in parts if part.kind not in RUNNING]
        running = {part.id: _whole_part(part) for part in parts if part.kind in RUNNING and part.blocks}
        if not any(block.type == "heading" for part in text_parts for block in part.blocks):
            return "parts", {**{part.id: _whole_part(part) for part in text_parts if part.blocks}, **running}
        return "headings", {**self._from_headings(text_parts), **running}

    @staticmethod
    def _from_headings(parts: List[PartData]) -> Dict[str, SectionData]:
        sections: Dict[str, SectionData] = {}
        used: Dict[str, int] = {}
        front_matter: List[str] = []
        current = None

        for part in parts:
            for block in part.blocks:
                if block.type == "heading":
                    current = unique(slug(block.text), used)
                    sections[current] = SectionData(title=block.text, level=block.level or 1, part=part.id, blocks=[])
                if current is None:
                    front_matter.append(block.id)
                    continue
                sections[current].blocks.append(block.id)

        if not front_matter:
            return sections
        front = SectionData(title="Front matter", level=0, part=parts[0].id, blocks=front_matter)
        return {"front_matter": front, **sections}


def _whole_part(part: PartData) -> SectionData:
    return SectionData(title=part.kind.label().capitalize(), level=1, part=part.id,
                       blocks=[block.id for block in part.blocks])
