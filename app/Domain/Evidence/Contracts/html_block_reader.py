"""HtmlBlockReader: turns HTML (an email body) into blocks (Laravel: an interface in Contracts/)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Dict, List, Tuple

from app.Domain.Evidence.Data.structured_document import BlockData, ImageBlockData, LinkData


class HtmlBlockReader(ABC):
    @abstractmethod
    def read(self, html: str, pictures: Dict[str, ImageBlockData]) -> Tuple[List[BlockData], List[LinkData]]:
        """Blocks in reading order (without ids) and links.

        `pictures` maps a Content-ID (lower case, without < >) to the image block of the picture
        that <img src="cid:..."> shows.
        """
