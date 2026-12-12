"""PictureBlocks: an image block for a picture's bytes, with its fingerprint and size.

    block = PictureBlocks().block(data, file="images/body_1.png", alt_text="Screenshot")

The fingerprint (sha256) is the key of the image analysis: the same picture is analysed once,
wherever it appears. Formats Pillow cannot open (EMF, WMF on Linux) get no size, but are kept.
"""
from __future__ import annotations

import hashlib
import io
from typing import Optional

from PIL import Image

from app.Domain.Evidence.Data.structured_document import ImageBlockData


class PictureBlocks:
    def block(self, data: bytes, file: str, alt_text: Optional[str] = None, icon: bool = False) -> ImageBlockData:
        width, height = self.size(data)
        return ImageBlockData(id="", file=file, sha256=hashlib.sha256(data).hexdigest(), width=width, height=height,
                              alt_text=alt_text or None, icon=icon)

    @staticmethod
    def size(data: bytes):
        try:
            with Image.open(io.BytesIO(data)) as image:
                return image.size
        except Exception:
            return None, None
