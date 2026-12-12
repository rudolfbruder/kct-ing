"""MsgFactory: a fake Outlook email (.msg), the same content as EmlFactory.

    MsgFactory().make()                  bytes of the evidence email (see fake_email.py)
    MsgFactory().make(some_fake_email)   bytes of another FakeEmail

A .msg file is an OLE compound file (a small file system inside one file) that holds MAPI
properties, as described in Microsoft's [MS-OXMSG]. It is written with extract-msg's OleWriter.
Each property is either a fixed-size value in the `__properties_version1.0` stream or, for text
and binary data, its own stream named `__substg1.0_<property id><type>`.
"""
from __future__ import annotations

import io
import struct
from datetime import datetime, timezone
from typing import List, Optional, Tuple

from extract_msg.ole_writer import OleWriter

from tests.factories.fake_email import Attachment, FakeEmail, evidence_email

# MAPI property types
PT_LONG, PT_SYSTIME, PT_UNICODE, PT_BINARY, PT_OBJECT = 0x0003, 0x0040, 0x001F, 0x0102, 0x000D
# Recipient kinds
MAPI_TO, MAPI_CC = 1, 2
# How an attachment is stored
ATTACH_BY_VALUE, ATTACH_EMBEDDED_MSG = 1, 5


class MsgFactory:
    name = "EV-21_evidence_email_SAMPLE.msg"

    def make(self, email: Optional[FakeEmail] = None) -> bytes:
        writer = OleWriter()
        # The named-property map must exist, even empty, or readers refuse the file.
        writer.addEntry(["__nameid_version1.0"], storage=True)
        for stream in ("00020102", "00030102", "00040102"):
            writer.addEntry(["__nameid_version1.0", f"__substg1.0_{stream}"], data=b"")

        self._message(writer, [], email or evidence_email())
        buffer = io.BytesIO()
        writer.write(buffer)
        return buffer.getvalue()

    def _message(self, writer: OleWriter, base: list, email: FakeEmail) -> None:
        """Write one email under `base` (the root, or the storage of an attached email)."""
        props = _Properties()
        props.string(0x001A, "IPM.Note")                       # message class: an email
        props.string(0x0037, email.subject)
        props.string(0x0C1A, email.sender[0])                  # sender name
        props.string(0x0C1F, email.sender[1])                  # sender address
        props.string(0x0042, email.sender[0])                  # "sent representing" name
        props.string(0x0065, email.sender[1])                  # "sent representing" address
        props.string(0x0E04, "; ".join(name for name, _ in email.to))   # display To
        props.string(0x0E03, "; ".join(name for name, _ in email.cc))   # display Cc
        props.string(0x1000, email.text)                       # plain-text body
        if email.html:
            props.binary(0x1013, email.html.encode("utf-8"))   # HTML body
        props.time(0x0039, email.sent_at)                      # client submit time
        props.time(0x0E06, email.sent_at)                      # delivery time
        props.string(0x007D, self._headers(email))             # the internet headers
        props.write_streams(writer, base)

        recipients = [(person, MAPI_TO) for person in email.to] + [(person, MAPI_CC) for person in email.cc]
        for index, ((name, address), kind) in enumerate(recipients):
            self._recipient(writer, base + [f"__recip_version1.0_#{index:08X}"], name, address, kind)

        for index, attachment in enumerate(email.attachments):
            self._attachment(writer, base + [f"__attach_version1.0_#{index:08X}"], index, attachment)

        # The header of the property stream holds the counts of recipients and attachments.
        # The top-level message has a 32-byte header, an attached message 24 bytes.
        counts = struct.pack("<IIII", len(recipients), len(email.attachments), len(recipients), len(email.attachments))
        header = b"\0" * 8 + counts + (b"\0" * 8 if not base else b"")
        props.write_fixed(writer, base, header)

    def _recipient(self, writer: OleWriter, storage: list, name: str, address: str, kind: int) -> None:
        writer.addEntry(storage, storage=True)
        props = _Properties()
        props.string(0x3001, name)
        props.string(0x3002, "SMTP")
        props.string(0x3003, address)
        props.string(0x39FE, address)
        props.long(0x0C15, kind)
        props.write_streams(writer, storage)
        props.write_fixed(writer, storage, b"\0" * 8)

    def _attachment(self, writer: OleWriter, storage: list, index: int, attachment: Attachment) -> None:
        writer.addEntry(storage, storage=True)
        props = _Properties()
        props.long(0x0E21, index)                              # attachment number

        if attachment.message is not None:
            # An attached email is a whole message stored inside the attachment's storage.
            props.long(0x3705, ATTACH_EMBEDDED_MSG)
            props.string(0x3001, attachment.message.subject)
            inner = storage + ["__substg1.0_3701000D"]
            writer.addEntry(inner, storage=True)
            self._message(writer, inner, attachment.message)
            props.fixed.append(((0x3701 << 16) | PT_OBJECT, struct.pack("<II", 0xFFFFFFFF, 4)))
        else:
            props.long(0x3705, ATTACH_BY_VALUE)
            props.string(0x3001, attachment.name)              # display name
            props.string(0x3707, attachment.name)              # long file name
            props.string(0x370E, attachment.mime)
            if attachment.content_id:
                props.string(0x3712, attachment.content_id)    # shown inside the HTML body
            props.binary(0x3701, attachment.data)              # the file itself

        props.write_streams(writer, storage)
        props.write_fixed(writer, storage, b"\0" * 8)

    @staticmethod
    def _headers(email: FakeEmail) -> str:
        def people(persons: List[Tuple[str, str]]) -> str:
            return ", ".join(f"{name} <{address}>" for name, address in persons)

        lines = [f"From: {email.sender[0]} <{email.sender[1]}>", f"To: {people(email.to)}"]
        if email.cc:
            lines.append(f"Cc: {people(email.cc)}")
        lines += [f"Subject: {email.subject}",
                  f"Date: {email.sent_at.strftime('%a, %d %b %Y %H:%M:%S %z')}",
                  f"Message-ID: <{email.sent_at:%Y%m%d%H%M}.sample@example.com>",
                  "MIME-Version: 1.0"]
        return "\r\n".join(lines) + "\r\n\r\n"


class _Properties:
    """The MAPI properties of one message, recipient or attachment."""

    def __init__(self) -> None:
        self.fixed: List[Tuple[int, bytes]] = []    # (tag, 8-byte value) for the property stream
        self.streams: dict = {}                      # stream name -> data, for text and binary values

    def string(self, pid: int, text: str) -> None:
        data = text.encode("utf-16-le")
        self.streams[f"__substg1.0_{pid:04X}{PT_UNICODE:04X}"] = data
        self.fixed.append(((pid << 16) | PT_UNICODE, struct.pack("<II", len(data) + 2, 0)))

    def binary(self, pid: int, data: bytes) -> None:
        self.streams[f"__substg1.0_{pid:04X}{PT_BINARY:04X}"] = data
        self.fixed.append(((pid << 16) | PT_BINARY, struct.pack("<II", len(data), 0)))

    def long(self, pid: int, value: int) -> None:
        self.fixed.append(((pid << 16) | PT_LONG, struct.pack("<II", value, 0)))

    def time(self, pid: int, moment: datetime) -> None:
        # MAPI time: 100-nanosecond ticks since 1601-01-01 UTC.
        ticks = int((moment - datetime(1601, 1, 1, tzinfo=timezone.utc)).total_seconds() * 10_000_000)
        self.fixed.append(((pid << 16) | PT_SYSTIME, struct.pack("<Q", ticks)))

    def write_streams(self, writer: OleWriter, base: list) -> None:
        for name, data in self.streams.items():
            writer.addEntry(base + [name], data=data)

    def write_fixed(self, writer: OleWriter, base: list, header: bytes) -> None:
        # Each entry: tag (4 bytes), flags (4 bytes, 6 = readable and writable), value (8 bytes).
        entries = b"".join(struct.pack("<II", tag, 6) + value for tag, value in self.fixed)
        writer.addEntry(base + ["__properties_version1.0"], data=header + entries)
