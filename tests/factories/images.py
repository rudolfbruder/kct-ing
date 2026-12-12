"""Small fake pictures for the factories."""
from __future__ import annotations

import io

from PIL import Image, ImageDraw


def png(width: int = 320, height: int = 120, color=(230, 236, 245), text: str = "") -> bytes:
    """A plain PNG, optionally with one line of text on it (looks like a tiny screenshot)."""
    image = Image.new("RGB", (width, height), color)
    if text:
        ImageDraw.Draw(image).text((10, height // 2 - 6), text, fill=(20, 20, 20))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()
