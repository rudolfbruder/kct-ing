"""ParseAttachments: files embedded in the PDF, saved as attachments/<n>_<name>.

An embedded PDF is parsed with the same parser and nested under "document" (its pictures go
to attachments/<n>_<name>.parts/). Other files are saved and listed as not_parsed. A broken
attachment never stops the rest: it is listed as failed, with a warning. At most 3 levels deep.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import PurePosixPath
from typing import Callable

from app.Domain.Evidence.Data.structured_document import AttachmentData, ParsedEvidence
from app.Domain.Evidence.Parsers.Pdf.pdf_parse_context import PdfParseContext

MAX_DEPTH = 3

# (data, name, prefix, depth) -> ParsedEvidence: the parser itself, for PDFs inside the PDF
NestedParser = Callable[[bytes, str, str, int], ParsedEvidence]


class ParseAttachments:
    def __init__(self, nested: NestedParser) -> None:
        self.nested = nested

    def handle(self, context: PdfParseContext) -> None:
        for index, item in enumerate(context.layout.attachments, start=1):
            safe = re.sub(r"[^A-Za-z0-9._-]+", "_", item.name).strip("._") or "attachment"
            path = f"{context.prefix}attachments/{index}_{safe}"
            context.assets[path] = item.data
            kind = PurePosixPath(item.name).suffix.lower().lstrip(".") or "unknown"
            entry = dict(name=item.name, kind=kind, file=path, size_bytes=len(item.data),
                         sha256=hashlib.sha256(item.data).hexdigest(), page=item.page,
                         description=item.description, status="not_parsed", document=None)
            if kind == "pdf" and context.depth < MAX_DEPTH:
                try:
                    inner = self.nested(item.data, item.name, f"{path}.parts/", context.depth + 1)
                    entry.update(status="parsed", document=inner.document)
                    context.assets.update(inner.assets)
                except Exception as exc:  # a broken attachment must not stop the rest
                    entry["status"] = "failed"
                    context.warnings.append(f"attachment {item.name}: could not be read ({exc})")
            elif kind != "pdf":
                entry["note"] = "only PDF files are parsed in this version"
            context.attachments.append(AttachmentData(**entry))
