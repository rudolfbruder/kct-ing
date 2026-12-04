"""ParseImages: pictures as files, logos on most pages listed once, scanned pages found.

- A picture on at least 3 pages and on half of all pages (a logo) goes to repeated_images.
- Pictures smaller than 20 x 20 points (icons, bullets) are left out.
- A page without text of its own and with a picture over half of it is a scan.
- Pictures are saved once per picture object, as images/p<page>_<n>.<png|jpg|jp2>.
"""
from __future__ import annotations

from typing import Dict, Optional

from app.Domain.Evidence.Data.structured_document import RepeatedImageData
from app.Domain.Evidence.Parsers.Pdf.pdf_images import image_file
from app.Domain.Evidence.Parsers.Pdf.pdf_parse_context import Block, PdfParseContext, bbox


class ParseImages:
    def handle(self, context: PdfParseContext) -> None:
        layout = context.layout
        on_pages: Dict[int, set] = {}
        for page in layout.pages:
            for use in page.images:
                if use.ref is not None:
                    on_pages.setdefault(use.ref, set()).add(page.number)
        count = len(layout.pages)
        repeated_refs = {ref for ref, pages in on_pages.items() if len(pages) >= 3 and len(pages) * 2 >= count}
        saved: Dict[int, Optional[dict]] = {}

        def save(ref: Optional[int], page: int, index: int) -> Optional[dict]:
            if ref in saved:
                return saved[ref]
            picture = image_file(layout.reader, ref)
            info = None
            if picture is not None:
                path = f"{context.prefix}images/p{page}_{index}.{picture.extension}"
                context.assets[path] = picture.data
                info = {"file": path, "format": picture.extension, "width_px": picture.width,
                        "height_px": picture.height}
            if ref is not None:
                saved[ref] = info
            return info

        for ref in sorted(repeated_refs):
            info = save(ref, min(on_pages[ref]), 0) or {"file": None}
            context.repeated_images.append(RepeatedImageData(**info, pages=sorted(on_pages[ref])))
        for page in layout.pages:
            area = page.width * page.height
            big = [u for u in page.images if u.area >= 0.5 * area]
            if page.number not in context.with_text and big:
                context.scanned.add(page.number)
            index = 0
            for use in sorted(page.images, key=lambda u: (u.top, u.x0)):
                if use.ref in repeated_refs or use.area < 400:
                    continue
                index += 1
                info = save(use.ref, page.number, index)
                if info is None:
                    context.warnings.append(f"page {page.number}: a picture could not be saved (format not supported)")
                    info = {"file": None}
                data = {**info, "bbox": bbox(use.x0, use.top, use.x1, use.bottom),
                        "scan": page.number in context.scanned and use in big}
                context.blocks.append(Block("image", page.number, use.top, use.x0, data))
