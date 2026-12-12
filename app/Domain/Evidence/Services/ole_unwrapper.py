"""OleUnwrapper: the original file inside an object Office embedded in a document.

    name, data = OleUnwrapper().unwrap(blob, "oleObject1.bin", prog_id="Package")

Word and Excel store an inserted file in one of these ways; the result is always a file with a
sensible name that the right parser can read:

    stored as                                    example                         result
    the file itself (not OLE)                    a .docx dropped into Word       as it is
    OLE "Package" (stream \\x01Ole10Native)       Insert > Object > From file     the original file and name
    OLE with a CONTENTS stream                   a PDF as an Acrobat object      the PDF
    OLE with a Package stream                    an Office 2007+ file as object  the file in it
    OLE storage of an old Office file            an Excel 97 sheet               the whole storage, as .xls / .doc / .ppt
"""
from __future__ import annotations

import io
import struct
from pathlib import PurePosixPath
from typing import Tuple

import olefile

OLE_SIGNATURE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
OLD_OFFICE_EXTENSIONS = {"excel": ".xls", "word": ".doc", "powerpoint": ".ppt"}


class OleUnwrapper:
    def unwrap(self, blob: bytes, part_name: str, prog_id: str = "") -> Tuple[str, bytes]:
        stored_as = PurePosixPath(part_name).name
        if not blob.startswith(OLE_SIGNATURE):
            return stored_as, blob

        try:
            with olefile.OleFileIO(io.BytesIO(blob)) as ole:
                return self._from_ole(ole, stored_as, prog_id, blob)
        except (OSError, struct.error, ValueError):
            return stored_as, blob                       # a damaged wrapper: keep it as it is

    def _from_ole(self, ole: olefile.OleFileIO, stored_as: str, prog_id: str, blob: bytes) -> Tuple[str, bytes]:
        stem = PurePosixPath(stored_as).stem
        if ole.exists("\x01Ole10Native"):
            return self._native(ole.openstream("\x01Ole10Native").read(), stored_as)
        if ole.exists("CONTENTS"):
            contents = ole.openstream("CONTENTS").read()
            return (f"{stem}.pdf" if contents.startswith(b"%PDF") else f"{stem}.bin"), contents
        if ole.exists("Package"):
            return f"{stem}{_package_extension(prog_id)}", ole.openstream("Package").read()
        return f"{stem}{_old_office_extension(prog_id)}", blob

    @staticmethod
    def _native(stream: bytes, stored_as: str) -> Tuple[str, bytes]:
        """Read an Ole10Native stream: size, flags, name, source path, temp path, then the file."""
        try:
            position = 4 + 2                                     # total size, flags
            name, position = _c_string(stream, position)
            _, position = _c_string(stream, position)            # where the file was inserted from
            position += 4                                        # reserved, kind of object
            temp_length = struct.unpack_from("<I", stream, position)[0]
            position += 4 + temp_length                          # the temporary copy's path
            size = struct.unpack_from("<I", stream, position)[0]
            position += 4
            return (name or stored_as), stream[position:position + size]
        except struct.error:
            return stored_as, stream


def _c_string(data: bytes, start: int) -> Tuple[str, int]:
    """A text that ends with a zero byte, and the position after it."""
    end = data.index(b"\0", start)
    return data[start:end].decode("latin-1"), end + 1


def _package_extension(prog_id: str) -> str:
    lower = prog_id.lower()
    if lower.startswith("excel"):
        return ".xlsx"
    if lower.startswith("powerpoint"):
        return ".pptx"
    return ".docx"


def _old_office_extension(prog_id: str) -> str:
    lower = prog_id.lower()
    for program, extension in OLD_OFFICE_EXTENSIONS.items():
        if lower.startswith(program):
            return extension
    return ".bin"
