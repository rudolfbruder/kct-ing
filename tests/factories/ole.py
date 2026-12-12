"""Fake OLE objects, the way Word and Excel store files inserted with Insert > Object.

    ole_file({"CONTENTS": pdf_bytes})       an OLE compound file with the given streams
    ole_package("approval.msg", data)       an OLE "Package": any file wrapped with its name

An OLE compound file is a small file system inside one file. Office wraps an inserted file in
one when it has no own program to show it: the file goes into a stream named "\\x01Ole10Native"
together with its original name.
"""
from __future__ import annotations

import io
import struct
from typing import Dict

from extract_msg.ole_writer import OleWriter


def ole_file(streams: Dict[str, bytes]) -> bytes:
    writer = OleWriter()
    for name, data in streams.items():
        writer.addEntry([name], data=data)
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def ole_package(name: str, data: bytes) -> bytes:
    """Wrap a file as Office does for Insert > Object > Create from file."""
    label = name.encode("latin-1") + b"\0"
    source_path = (f"C:\\Users\\sample\\{name}").encode("latin-1") + b"\0"
    temp_path = (f"C:\\Temp\\{name}").encode("latin-1") + b"\0"
    native = (
        struct.pack("<H", 2)                              # flags
        + label                                            # the name shown under the icon
        + source_path                                      # where the file was inserted from
        + struct.pack("<HH", 0, 3)                         # reserved, 3 = an embedded file
        + struct.pack("<I", len(temp_path)) + temp_path    # temporary copy Office made
        + struct.pack("<I", len(data)) + data              # the file itself
    )
    stream = struct.pack("<I", len(native)) + native       # total size in front
    return ole_file({"\x01Ole10Native": stream})
