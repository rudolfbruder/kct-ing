"""Pictures out of a PDF as files people can open: JPEG as it is, other pictures as PNG.

    picture = image_file(reader, object_number)      ImageFile(extension, data, width, height) or None

Pure Python (zlib only). What can be saved:
    DCTDecode (JPEG)                 the bytes as they are, .jpg
    JPXDecode (JPEG 2000)            the bytes as they are, .jp2
    FlateDecode or no filter         8-bit gray, RGB or a palette (Indexed): written as .png
    1-bit black and white            (most scans) written as a gray .png
Other pictures (CMYK, LZW, CCITT fax, 16-bit, ...) return None: the JSON then still says
where the picture is, only without a file.
"""
from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass
from typing import Optional

from services.evidences.pdf_lite import PdfReader, Stream


@dataclass
class ImageFile:
    extension: str
    data: bytes
    width: int
    height: int


def _png(width: int, height: int, color_type: int, rows: bytes, palette: bytes = b"") -> bytes:
    """A PNG file; `rows` are already PNG rows (each starts with its filter byte)."""
    def chunk(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)

    head = struct.pack(">IIBBBBB", width, height, 8, color_type, 0, 0, 0)
    out = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head)
    if palette:
        out += chunk(b"PLTE", palette)
    return out + chunk(b"IDAT", zlib.compress(rows, 6)) + chunk(b"IEND", b"")


def image_file(reader: PdfReader, number: Optional[int]) -> Optional[ImageFile]:
    if number is None:
        return None
    stream = reader.objects.get(number)
    if not isinstance(stream, Stream):
        return None
    info = stream.dict
    resolve = reader.resolve
    width, height = resolve(info.get("Width")), resolve(info.get("Height"))
    if not isinstance(width, int) or not isinstance(height, int) or width <= 0 or height <= 0:
        return None
    filters = resolve(info.get("Filter"))
    filters = [str(f) for f in (filters if isinstance(filters, list) else [filters] if filters else [])]
    if filters and filters[-1] in ("DCTDecode", "DCT", "JPXDecode"):
        data = _unwrap(stream.raw, filters[:-1])
        extension = "jp2" if filters[-1] == "JPXDecode" else "jpg"
        return ImageFile(extension, data, width, height) if data is not None else None
    data = _unwrap(stream.raw, filters)
    if data is None:
        return None
    bits = resolve(info.get("BitsPerComponent")) or 8
    mask = resolve(info.get("ImageMask"))
    space = resolve(info.get("ColorSpace"))
    palette = b""
    if mask is True:
        bits, colors, color_type = 1, 1, 0
    elif isinstance(space, list) and space and space[0] in ("Indexed", "I"):
        base = resolve(space[1]) if len(space) > 1 else None
        lookup = resolve(space[3]) if len(space) > 3 else b""
        lookup = lookup.data() if isinstance(lookup, Stream) else lookup
        if base not in ("DeviceRGB", "RGB") or not isinstance(lookup, (bytes, bytearray)) or bits != 8:
            return None
        palette, colors, color_type = bytes(lookup)[:768], 1, 3
    else:
        name = space[0] if isinstance(space, list) and space else space
        if name in ("ICCBased",) and isinstance(space, list) and len(space) > 1:
            profile = resolve(space[1])
            count = resolve(profile.dict.get("N")) if isinstance(profile, Stream) else 3
            name = {1: "DeviceGray", 3: "DeviceRGB"}.get(count, "other")
        if name in ("DeviceGray", "G", "CalGray"):
            colors, color_type = 1, 0
        elif name in ("DeviceRGB", "RGB", "CalRGB"):
            colors, color_type = 3, 2
        else:
            return None
    params = resolve(info.get("DecodeParms"))
    params = params[0] if isinstance(params, list) and params else params
    predictor = int(resolve(params.get("Predictor")) or 1) if isinstance(params, dict) else 1
    if bits == 1:
        decode = resolve(info.get("Decode"))
        inverted = isinstance(decode, list) and len(decode) >= 2 and decode[0] == 1
        rows = _one_bit_rows(data, width, height, invert=inverted, predicted=predictor >= 10)
        return ImageFile("png", _png(width, height, 0, rows), width, height) if rows else None
    if bits != 8:
        return None
    stride = width * colors
    if predictor >= 10:                     # already PNG rows: keep them as they are
        if len(data) < (stride + 1) * height:
            return None
        rows = data[:(stride + 1) * height]
    else:
        if len(data) < stride * height:
            return None
        rows = b"".join(b"\x00" + data[r * stride:(r + 1) * stride] for r in range(height))
    return ImageFile("png", _png(width, height, color_type, rows, palette), width, height)


def _unwrap(data: bytes, filters) -> Optional[bytes]:
    """Undo the text and zip filters (ASCII85, ASCIIHex, Flate); None for any other filter."""
    import base64
    import re

    for name in filters:
        try:
            if name in ("FlateDecode", "Fl"):
                data = zlib.decompress(data)
            elif name in ("ASCII85Decode", "A85"):
                data = base64.a85decode(data.strip().split(b"~>")[0].lstrip(b"<~"), adobe=False)
            elif name in ("ASCIIHexDecode", "AHx"):
                hexa = re.sub(rb"[^0-9A-Fa-f]", b"", data.split(b">")[0])
                data = bytes.fromhex((hexa + b"0" * (len(hexa) % 2)).decode())
            else:
                return None
        except (zlib.error, ValueError):
            return None
    return data


def _one_bit_rows(data: bytes, width: int, height: int, invert: bool, predicted: bool) -> bytes:
    stride = (width + 7) // 8
    if predicted:
        return b""                          # rare for 1-bit pictures: not supported
    if len(data) < stride * height:
        return b""
    rows = bytearray()
    for r in range(height):
        line = data[r * stride:(r + 1) * stride]
        rows.append(0)
        for x in range(width):
            bit = (line[x >> 3] >> (7 - (x & 7))) & 1
            if invert:
                bit ^= 1
            rows.append(255 if bit else 0)
    return bytes(rows)
