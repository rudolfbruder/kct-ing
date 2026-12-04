"""Outlook email (.msg) to PDF with nothing but Python itself.

    email = read_msg(data)          # subject, from, to, cc, date, body, attachments
    to_pdf(Path("mail.msg"), Path("mail.pdf"))

A .msg is an OLE file ([MS-OXMSG]); it is read with app/Domain/Evidence/Services/ole.py. The PDF shows
From, To, Cc, Date, Subject, the body (the plain text version; when there is only HTML, the
HTML turned into text), and the list of attachments. The attachments themselves are returned
by read_msg (name and bytes; an attached email as .msg bytes), so the bucket can convert them.
"""
from __future__ import annotations

import html
import re
import struct
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from app.Domain.Evidence.Services.docx_builtin import Para, Run, render
from app.Domain.Evidence.Exceptions import ConversionError
from app.Domain.Evidence.Services.ole import OleError, ole_streams

PROPS = "__properties_version1.0"


@dataclass
class Email:
    subject: str = ""
    sender: str = ""
    to: str = ""
    cc: str = ""
    date: str = ""
    body: str = ""
    attachments: List[Tuple[str, bytes]] = field(default_factory=list)


def read_msg(data: bytes) -> Email:
    try:
        streams = ole_streams(data)
    except (OleError, struct.error) as exc:
        raise ConversionError(f"not an Outlook email: {exc}") from exc
    if PROPS not in streams:
        raise ConversionError("not an Outlook email (no MAPI properties)")
    return _message(streams, "", top=True)


def _message(streams: Dict[str, bytes], prefix: str, top: bool) -> Email:
    def text(pid: str) -> str:
        for kind, codec in (("001f", "utf-16-le"), ("001e", "cp1252")):
            raw = streams.get(f"{prefix}__substg1.0_{pid}{kind}")
            if raw is not None:
                return raw.decode(codec, errors="replace").rstrip("\0")
        return ""

    email = Email(subject=text("0037"), to=text("0e04"), cc=text("0e03"))
    name, address = text("0c1a") or text("0042"), text("0c1f") or text("0065") or text("5d01")
    email.sender = f"{name} <{address}>" if name and address and name != address else name or address
    email.date = _date(streams.get(f"{prefix}{PROPS}", b""), 32 if top else 24)
    email.body = text("1000").replace("\r\n", "\n").strip()
    if not email.body:
        raw_html = streams.get(f"{prefix}__substg1.0_10130102") or text("1013").encode("utf-8")
        email.body = _html_text(raw_html.decode("utf-8", errors="replace")) if raw_html else ""

    folders = sorted({path.split("/")[len(prefix.split("/")) - 1] for path in streams
                      if path.startswith(prefix + "__attach_version1.0_#")})
    for folder in folders:
        base = prefix + folder + "/"
        embedded = base + "__substg1.0_3701000d/"
        if any(path.startswith(embedded) for path in streams):     # an attached email
            inner = {path[len(embedded):]: content for path, content in streams.items() if path.startswith(embedded)}
            subject = _message(inner, "", top=False).subject or "email"
            email.attachments.append((f"{_safe(subject)}.msg", _rebuild_msg(inner)))
            continue
        data = streams.get(base + "__substg1.0_37010102")
        if data is None:
            continue
        name = ""
        for pid in ("3707", "3704", "3001"):
            for kind, codec in (("001f", "utf-16-le"), ("001e", "cp1252")):
                raw = streams.get(f"{base}__substg1.0_{pid}{kind}")
                if raw and not name:
                    name = raw.decode(codec, errors="replace").rstrip("\0")
        email.attachments.append((name or f"attachment_{len(email.attachments) + 1}", data))
    return email


def _date(props: bytes, header: int) -> str:
    """The sent date (PR_CLIENT_SUBMIT_TIME 0x0039, else PR_MESSAGE_DELIVERY_TIME 0x0E06)."""
    found = {}
    for pos in range(header, len(props) - 15, 16):
        tag, = struct.unpack_from("<I", props, pos)
        if tag in (0x00390040, 0x0E060040):
            ticks, = struct.unpack_from("<Q", props, pos + 8)
            found[tag] = ticks
    ticks = found.get(0x00390040) or found.get(0x0E060040)
    if not ticks:
        return ""
    try:
        moment = datetime(1601, 1, 1, tzinfo=timezone.utc) + timedelta(microseconds=ticks // 10)
    except OverflowError:
        return ""
    return moment.strftime("%Y-%m-%d %H:%M UTC")


def _html_text(markup: str) -> str:
    markup = re.sub(r"(?is)<(script|style|head).*?</\1>", "", markup)
    markup = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</tr>|</li>|</h\d>", "\n", markup)
    markup = re.sub(r"(?i)<li[^>]*>", "• ", markup)
    markup = re.sub(r"(?i)</t[dh]>", " | ", markup)
    markup = re.sub(r"<[^>]+>", "", markup)
    lines = [re.sub(r"[ \t\xa0]+", " ", html.unescape(line)).strip() for line in markup.split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def _safe(name: str) -> str:
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .")[:80] or "email"


def _rebuild_msg(streams: Dict[str, bytes]) -> bytes:
    """An attached email as a .msg of its own. Without a package to write OLE files, the
    streams are kept in a small container read back by read_msg_container."""
    out = bytearray(b"KCTMSG1\0")
    for path, content in streams.items():
        name = path.encode("utf-8")
        out += struct.pack("<II", len(name), len(content)) + name + content
    return bytes(out)


def read_any(data: bytes) -> Email:
    """A .msg file, or an attached email kept by _rebuild_msg."""
    if data.startswith(b"KCTMSG1\0"):
        streams, pos = {}, 8
        while pos < len(data):
            name_len, size = struct.unpack_from("<II", data, pos)
            pos += 8
            name = data[pos:pos + name_len].decode("utf-8")
            pos += name_len
            streams[name] = data[pos:pos + size]
            pos += size
        if PROPS in streams:
            # an embedded message's property header is 24 bytes
            return _message(streams, "", top=False)
        raise ConversionError("attached email not readable")
    return read_msg(data)


def blocks(email: Email) -> list:
    out: list = [Para([Run(email.subject or "(no subject)")], style="h1")]
    for label, value in (("From", email.sender), ("To", email.to), ("Cc", email.cc), ("Date", email.date)):
        if value:
            out.append(Para([Run(f"{label}: ", bold=True), Run(value)]))
    out.append(Para([Run("")]))
    for line in (email.body or "(no text)").split("\n"):
        out.append(Para([Run(line)]))
    if email.attachments:
        out.append(Para([Run(f"Attachments ({len(email.attachments)})")], style="h3"))
        for name, data in email.attachments:
            out.append(Para([Run(f"{name} ({len(data) / 1024:.0f} KB)")], prefix="• "))
    return out


def to_pdf(source: Path, pdf: Path) -> Path:
    email = read_any(Path(source).read_bytes())
    return render(blocks(email), pdf, email.subject or Path(source).stem)
