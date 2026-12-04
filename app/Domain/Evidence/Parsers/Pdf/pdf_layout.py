"""PdfLayout: where every word, line and picture sits on a PDF page (pure Python, no packages).

    layout = read_layout(pdf_bytes)
    layout.pages[0].words            Word(text, x0, x1, top, bottom, size, bold)
    layout.pages[0].rules            Rule(x0, top, x1, bottom): drawn lines and thin boxes
    layout.pages[0].images           ImageUse(ref, x0, top, x1, bottom)
    layout.outline                   bookmarks: Bookmark(title, level, page, top)
    layout.attachments               files embedded in the PDF: Attachment(name, data, page)
    layout.info                      title, author, ... from the PDF's Info dictionary

Built on app/Support/Pdf/pdf_lite.py, which reads the file. This module plays the page's
drawing commands (the "content stream") and keeps the position, size and font of each
letter, the straight lines (table borders) and the pictures.

Positions are in PDF points (1/72 inch), measured from the TOP-LEFT corner of the page, so
"top" grows down the page as people read. Values are rounded to 0.1 point, so the same file
always gives the same numbers.

Limits: text that is rotated is read as if it were straight; curves are ignored (only
straight horizontal and vertical lines matter for tables); a page without a text layer (a
scan) has pictures but no words.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from app.Support.Pdf.pdf_lite import (WHITE, Name, Op, PdfReader, Ref, Stream, _Font, _Parser)
from app.Support.Pdf.simple_pdf import _BOLD, _REGULAR

Matrix = Tuple[float, float, float, float, float, float]
IDENTITY: Matrix = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


def multiply(m1: Matrix, m2: Matrix) -> Matrix:
    """m1 then m2 (PDF matrices, row vectors)."""
    a1, b1, c1, d1, e1, f1 = m1
    a2, b2, c2, d2, e2, f2 = m2
    return (a1 * a2 + b1 * c2, a1 * b2 + b1 * d2,
            c1 * a2 + d1 * c2, c1 * b2 + d1 * d2,
            e1 * a2 + f1 * c2 + e2, e1 * b2 + f1 * d2 + f2)


def apply(m: Matrix, x: float, y: float) -> Tuple[float, float]:
    a, b, c, d, e, f = m
    return a * x + c * y + e, b * x + d * y + f


def r1(value: float) -> float:
    """Rounded to 0.1, and never -0.0, so JSON output is stable."""
    value = round(value, 1)
    return 0.0 if value == 0 else value


# --- what a page holds ----------------------------------------------------------------------

@dataclass
class Glyph:
    text: str
    x0: float
    x1: float
    baseline: float      # from the top of the page
    size: float
    bold: bool
    space: bool          # a space character: it ends a word


@dataclass
class Word:
    text: str
    x0: float
    x1: float
    top: float
    bottom: float
    size: float
    bold: bool

    @property
    def middle_x(self) -> float:
        return (self.x0 + self.x1) / 2

    @property
    def middle_y(self) -> float:
        return (self.top + self.bottom) / 2


@dataclass
class Rule:
    """A straight horizontal or vertical line (a drawn line, or a box thin enough to be one)."""
    x0: float
    top: float
    x1: float
    bottom: float

    @property
    def horizontal(self) -> bool:
        return (self.x1 - self.x0) >= (self.bottom - self.top)


@dataclass
class ImageUse:
    ref: Optional[int]        # object number of the picture; None for an inline picture
    x0: float
    top: float
    x1: float
    bottom: float

    @property
    def area(self) -> float:
        return max(0.0, self.x1 - self.x0) * max(0.0, self.bottom - self.top)


@dataclass
class LinkUse:
    """A clickable web link: its target and its box on the page."""
    uri: str
    x0: float
    top: float
    x1: float
    bottom: float


@dataclass
class PageLayout:
    number: int               # 1, 2, ...
    width: float
    height: float
    words: List[Word] = field(default_factory=list)
    rules: List[Rule] = field(default_factory=list)
    images: List[ImageUse] = field(default_factory=list)
    links: List[LinkUse] = field(default_factory=list)


@dataclass
class FormField:
    """A fillable field of the PDF's form (AcroForm), with what was filled in."""
    name: str                 # full name, parts joined with "."
    kind: str                 # text | checkbox | radio | choice | signature | button
    value: Optional[str]      # the text, the chosen option, or the state of a box ("Yes", "Off")
    checked: Optional[bool]   # check boxes and radio buttons only
    page: Optional[int]
    box: Optional[Tuple[float, float, float, float]]    # x0, top, x1, bottom


@dataclass
class Bookmark:
    title: str
    level: int                # 1 for top level
    page: Optional[int]       # 1-based; None when the bookmark points nowhere we can find
    top: Optional[float]


@dataclass
class Attachment:
    name: str
    data: bytes
    page: Optional[int]       # the page of a paperclip annotation; None for a file of the whole PDF
    description: str = ""


@dataclass
class DocumentLayout:
    pages: List[PageLayout]
    outline: List[Bookmark]
    attachments: List[Attachment]
    info: Dict[str, str]
    reader: PdfReader
    form_fields: List[FormField] = field(default_factory=list)


# --- text strings in the PDF's own dictionaries (titles, bookmarks, file names) -------------

def pdf_string(value) -> str:
    if isinstance(value, Name):
        return str(value)
    if not isinstance(value, (bytes, bytearray)):
        return "" if value is None else str(value)
    raw = bytes(value)
    if raw[:2] == b"\xfe\xff":
        return raw[2:].decode("utf-16-be", "replace")
    if raw[:3] == b"\xef\xbb\xbf":
        return raw[3:].decode("utf-8", "replace")
    return raw.decode("cp1252", "replace")


# --- fonts with widths ----------------------------------------------------------------------

BOLD_NAME = re.compile(r"bold|black|heavy|semibold|demibold|extrabold", re.I)


class MeasuredFont(_Font):
    """pdf_lite's font, plus the width of every character and whether it is bold."""

    def __init__(self, reader: PdfReader, font: dict) -> None:
        super().__init__(reader, font)
        resolve = reader.resolve
        base = str(resolve(font.get("BaseFont")) or "")
        descendant = None
        if font.get("Subtype") == "Type0":
            kids = resolve(font.get("DescendantFonts")) or []
            descendant = resolve(kids[0]) if kids else None
            if isinstance(descendant, dict):
                base = base or str(resolve(descendant.get("BaseFont")) or "")
        descriptor = resolve((descendant or font).get("FontDescriptor")) if isinstance(descendant or font, dict) else None
        weight = descriptor.get("FontWeight") if isinstance(descriptor, dict) else None
        flags = descriptor.get("Flags") if isinstance(descriptor, dict) else None
        plain_name = base.split("+", 1)[-1]
        self.bold = bool(BOLD_NAME.search(plain_name)
                         or (isinstance(weight, (int, float)) and weight >= 600)
                         or (isinstance(flags, int) and flags & (1 << 18)))
        self.widths: Dict[int, float] = {}
        self.default_width = 500.0
        if isinstance(descendant, dict):
            self.default_width = float(resolve(descendant.get("DW")) or 1000)
            self._cid_widths(resolve(descendant.get("W")) or [], resolve)
        else:
            widths = resolve(font.get("Widths"))
            first = resolve(font.get("FirstChar"))
            if isinstance(widths, list) and isinstance(first, int):
                for index, width in enumerate(widths):
                    width = resolve(width)
                    if isinstance(width, (int, float)):
                        self.widths[first + index] = float(width)
            if isinstance(descriptor, dict) and isinstance(descriptor.get("MissingWidth"), (int, float)):
                self.default_width = float(descriptor["MissingWidth"])
            if not self.widths:
                self._standard_widths(plain_name)

    def _cid_widths(self, array: list, resolve) -> None:
        index = 0
        while index < len(array):
            first = resolve(array[index])
            nxt = resolve(array[index + 1]) if index + 1 < len(array) else None
            if isinstance(nxt, list):
                for offset, width in enumerate(nxt):
                    width = resolve(width)
                    if isinstance(width, (int, float)) and isinstance(first, int):
                        self.widths[first + offset] = float(width)
                index += 2
            else:
                last = nxt
                width = resolve(array[index + 2]) if index + 2 < len(array) else None
                if isinstance(first, int) and isinstance(last, int) and isinstance(width, (int, float)):
                    for code in range(first, min(last, first + 65535) + 1):
                        self.widths[code] = float(width)
                index += 3

    def _standard_widths(self, name: str) -> None:
        """The 14 standard fonts carry no widths in the file: use Helvetica's (Courier: 600)."""
        if name.lower().startswith("courier"):
            self.default_width = 600.0
            return
        table = _BOLD if self.bold else _REGULAR
        for code in range(32, 127):
            self.widths[code] = float(table[code - 32])
        self.default_width = 556.0

    def glyphs(self, raw: bytes) -> List[Tuple[int, str]]:
        """(code, text) per character code in a shown string."""
        if self.two_byte:
            codes = [int.from_bytes(raw[i:i + 2], "big") for i in range(0, len(raw) - 1, 2)]
        else:
            codes = list(raw)
        return [(c, self.map.get(c, self.base.get(c, ""))) for c in codes]

    def width(self, code: int) -> float:
        return self.widths.get(code, self.default_width)


# --- playing a page -------------------------------------------------------------------------

@dataclass
class _State:
    ctm: Matrix = IDENTITY
    font: Optional[MeasuredFont] = None
    size: float = 0.0
    char_space: float = 0.0
    word_space: float = 0.0
    scale: float = 1.0
    leading: float = 0.0
    rise: float = 0.0

    def copy(self) -> "_State":
        return _State(self.ctm, self.font, self.size, self.char_space, self.word_space, self.scale,
                      self.leading, self.rise)


class _PagePlayer:
    def __init__(self, reader: PdfReader, fonts: Dict[int, MeasuredFont], height: float, origin: Tuple[float, float]):
        self.reader = reader
        self.fonts = fonts
        self.height = height
        self.origin = origin                  # (x, y) of the visible box's lower-left corner
        self.glyphs: List[Glyph] = []
        self.rules: List[Rule] = []
        self.images: List[ImageUse] = []

    # positions from PDF space (y up) to page space (y down, from the visible top-left corner)
    def _x(self, x: float) -> float:
        return x - self.origin[0]

    def _top(self, y: float) -> float:
        return self.height - (y - self.origin[1])

    def _font(self, resources: dict, name: str) -> Optional[MeasuredFont]:
        fonts = self.reader.resolve(resources.get("Font")) or {}
        ref = fonts.get(name) if isinstance(fonts, dict) else None
        font = self.reader.resolve(ref)
        if not isinstance(font, dict):
            return None
        key = ref.num if isinstance(ref, Ref) else id(font)
        if key not in self.fonts:
            self.fonts[key] = MeasuredFont(self.reader, font)
        return self.fonts[key]

    def play(self, data: bytes, resources: dict, state: _State, depth: int = 0) -> None:
        parser, operands = _Parser(data), []
        stack: List[_State] = []
        tm = tlm = IDENTITY
        path: List[Tuple[str, list]] = []           # ("m"/"l"/"re"/"h", points)
        start = current = None
        while True:
            parser.skip()
            if parser.pos >= len(data):
                break
            if data.startswith(b"BI", parser.pos) and data[parser.pos + 2:parser.pos + 3] in WHITE:
                end = data.find(b"EI", parser.pos)                 # inline picture
                parser.pos = len(data) if end < 0 else end + 2
                self._image(None, state.ctm)
                operands = []
                continue
            try:
                value = parser.value()
            except Exception:
                break
            if not isinstance(value, Op):
                operands.append(value)
                continue
            op = str(value)
            nums = [float(v) for v in operands if isinstance(v, (int, float)) and not isinstance(v, bool)]
            # graphics state
            if op == "q":
                stack.append(state.copy())
            elif op == "Q":
                if stack:
                    state = stack.pop()
            elif op == "cm" and len(nums) >= 6:
                state.ctm = multiply(tuple(nums[-6:]), state.ctm)
            # paths (table borders)
            elif op == "m" and len(nums) >= 2:
                start = current = apply(state.ctm, nums[-2], nums[-1])
            elif op == "l" and len(nums) >= 2 and current is not None:
                point = apply(state.ctm, nums[-2], nums[-1])
                path.append(("l", [current, point]))
                current = point
            elif op in ("c", "v", "y") and len(nums) >= 2:
                current = apply(state.ctm, nums[-2], nums[-1])
            elif op == "re" and len(nums) >= 4:
                x, y, w, h = nums[-4:]
                corners = [apply(state.ctm, x, y), apply(state.ctm, x + w, y),
                           apply(state.ctm, x + w, y + h), apply(state.ctm, x, y + h)]
                path.append(("re", corners))
                start = current = corners[0]
            elif op == "h" and current is not None and start is not None:
                path.append(("l", [current, start]))
                current = start
            elif op in ("S", "s", "B", "B*", "b", "b*"):
                if op in ("s", "b", "b*") and current is not None and start is not None:
                    path.append(("l", [current, start]))
                self._stroke(path)
                path, start, current = [], None, None
            elif op in ("f", "F", "f*"):
                self._fill(path)
                path, start, current = [], None, None
            elif op == "n":
                path, start, current = [], None, None
            # text
            elif op == "BT":
                tm = tlm = IDENTITY
            elif op == "Tf" and len(operands) >= 2:
                state.font = self._font(resources, str(operands[-2]))
                state.size = nums[-1] if nums else state.size
            elif op == "Tc" and nums:
                state.char_space = nums[-1]
            elif op == "Tw" and nums:
                state.word_space = nums[-1]
            elif op == "Tz" and nums:
                state.scale = nums[-1] / 100.0
            elif op == "TL" and nums:
                state.leading = nums[-1]
            elif op == "Ts" and nums:
                state.rise = nums[-1]
            elif op in ("Td", "TD") and len(nums) >= 2:
                if op == "TD":
                    state.leading = -nums[-1]
                tlm = multiply((1, 0, 0, 1, nums[-2], nums[-1]), tlm)
                tm = tlm
            elif op == "Tm" and len(nums) >= 6:
                tm = tlm = tuple(nums[-6:])
            elif op == "T*":
                tlm = multiply((1, 0, 0, 1, 0, -state.leading), tlm)
                tm = tlm
            elif op in ("Tj", "'", '"', "TJ"):
                if op in ("'", '"'):
                    if op == '"' and len(nums) >= 2:
                        state.word_space, state.char_space = nums[0], nums[1]
                    tlm = multiply((1, 0, 0, 1, 0, -state.leading), tlm)
                    tm = tlm
                items = operands[-1] if operands else None
                items = items if isinstance(items, list) else [items]
                for item in items:
                    if isinstance(item, (bytes, bytearray)):
                        tm = self._show(bytes(item), state, tm)
                    elif isinstance(item, (int, float)) and not isinstance(item, bool):
                        tm = multiply((1, 0, 0, 1, -item / 1000.0 * state.size * state.scale, 0), tm)
            # pictures and forms
            elif op == "Do" and operands:
                xobjects = self.reader.resolve(resources.get("XObject")) or {}
                ref = xobjects.get(str(operands[-1])) if isinstance(xobjects, dict) else None
                obj = self.reader.resolve(ref)
                if isinstance(obj, Stream):
                    kind = obj.dict.get("Subtype")
                    if kind == "Image":
                        self._image(ref.num if isinstance(ref, Ref) else None, state.ctm)
                    elif kind == "Form" and depth < 6:
                        inner = self.reader.resolve(obj.dict.get("Resources")) or resources
                        matrix = self.reader.resolve(obj.dict.get("Matrix"))
                        form_state = state.copy()
                        if isinstance(matrix, list) and len(matrix) == 6:
                            form_state.ctm = multiply(tuple(float(v) for v in matrix), state.ctm)
                        self.play(obj.data(), inner, form_state, depth + 1)
            operands = []

    def _show(self, raw: bytes, state: _State, tm: Matrix) -> Matrix:
        font = state.font
        if font is None or state.size == 0:
            return tm
        for code, text in font.glyphs(raw):
            space = text == " " or (not font.two_byte and code == 32)
            advance = (font.width(code) / 1000.0 * state.size + state.char_space
                       + (state.word_space if (not font.two_byte and code == 32) else 0.0)) * state.scale
            full = multiply(tm, state.ctm)
            x0, y = apply(full, 0, state.rise)
            x1, _ = apply(full, advance, state.rise)
            size = abs(state.size) * math.hypot(full[2], full[3])
            if text:
                if x1 < x0:
                    x0, x1 = x1, x0
                self.glyphs.append(Glyph(text, self._x(x0), self._x(x1), self._top(y), size, font.bold,
                                         space or not text.strip()))
            tm = multiply((1, 0, 0, 1, advance, 0), tm)
        return tm

    def _image(self, ref: Optional[int], ctm: Matrix) -> None:
        points = [apply(ctm, x, y) for x, y in ((0, 0), (1, 0), (0, 1), (1, 1))]
        xs = [self._x(p[0]) for p in points]
        tops = [self._top(p[1]) for p in points]
        self.images.append(ImageUse(ref, min(xs), min(tops), max(xs), max(tops)))

    def _segment(self, a, b) -> None:
        x0, x1 = sorted((self._x(a[0]), self._x(b[0])))
        t0, t1 = sorted((self._top(a[1]), self._top(b[1])))
        if (x1 - x0) < 1.0 <= (t1 - t0) or (t1 - t0) < 1.0 <= (x1 - x0):     # straight only
            self.rules.append(Rule(x0, t0, x1, t1))

    def _stroke(self, path) -> None:
        for kind, points in path:
            if kind == "l":
                self._segment(*points)
            else:
                for i in range(4):
                    self._segment(points[i], points[(i + 1) % 4])

    def _fill(self, path) -> None:
        """A filled box thinner than 3 points is a line (Word draws table borders like that)."""
        for kind, points in path:
            if kind != "re":
                continue
            xs = [self._x(p[0]) for p in points]
            tops = [self._top(p[1]) for p in points]
            width, height = max(xs) - min(xs), max(tops) - min(tops)
            if height < 3 <= width:
                middle = (min(tops) + max(tops)) / 2
                self.rules.append(Rule(min(xs), middle, max(xs), middle))
            elif width < 3 <= height:
                middle = (min(xs) + max(xs)) / 2
                self.rules.append(Rule(middle, min(tops), middle, max(tops)))


# --- glyphs into words ----------------------------------------------------------------------

def _words(glyphs: List[Glyph]) -> List[Word]:
    """Letters on the same baseline, next to each other, become words."""
    rows: List[List[Glyph]] = []
    for glyph in sorted(glyphs, key=lambda g: (round(g.baseline, 1), g.x0)):
        if rows and abs(rows[-1][0].baseline - glyph.baseline) <= max(1.0, 0.25 * glyph.size):
            rows[-1].append(glyph)
        else:
            rows.append([glyph])
    words: List[Word] = []
    for row in rows:
        row.sort(key=lambda g: g.x0)
        current: List[Glyph] = []
        for glyph in row:
            if glyph.space:
                words.extend(_word(current))
                current = []
                continue
            if current and glyph.x0 - current[-1].x1 > 0.2 * max(glyph.size, current[-1].size):
                words.extend(_word(current))
                current = []
            current.append(glyph)
        words.extend(_word(current))
    return words


def _word(glyphs: List[Glyph]) -> List[Word]:
    if not glyphs:
        return []
    size = max(g.size for g in glyphs)
    baseline = max(g.baseline for g in glyphs)
    return [Word(text="".join(g.text for g in glyphs), x0=r1(glyphs[0].x0), x1=r1(max(g.x1 for g in glyphs)),
                 top=r1(baseline - 0.8 * size), bottom=r1(baseline + 0.2 * size), size=r1(size),
                 bold=sum(g.bold for g in glyphs) * 2 > len(glyphs))]


# --- the document ---------------------------------------------------------------------------

def _box(page: dict, reader: PdfReader) -> Tuple[float, float, float, float]:
    for key in ("CropBox", "MediaBox"):
        box = reader.resolve(page.get(key))
        if isinstance(box, list) and len(box) == 4:
            values = [float(reader.resolve(v) or 0) for v in box]
            x0, x1 = sorted((values[0], values[2]))
            y0, y1 = sorted((values[1], values[3]))
            if x1 > x0 and y1 > y0:
                return x0, y0, x1, y1
    return 0.0, 0.0, 595.28, 841.89


def read_layout(source) -> DocumentLayout:
    """The layout of every page of a PDF (bytes, a path or a binary stream)."""
    reader = PdfReader(source)
    fonts: Dict[int, MeasuredFont] = {}
    pages: List[PageLayout] = []
    for index, page in enumerate(reader.pages, start=1):
        x0, y0, x1, y1 = _box(page.dict, reader)
        width, height = x1 - x0, y1 - y0
        player = _PagePlayer(reader, fonts, height, (x0, y0))
        contents = reader.resolve(page.dict.get("Contents"))
        streams = contents if isinstance(contents, list) else [contents]
        data = b"\n".join(s.data() for s in (reader.resolve(x) for x in streams) if isinstance(s, Stream))
        try:
            player.play(data, reader.resolve(page.dict.get("Resources")) or {}, _State())
        except Exception:                       # a broken page: keep what was read
            pass
        layout = PageLayout(number=index, width=r1(width), height=r1(height))
        inside = [g for g in player.glyphs if -5 <= g.x0 <= width + 5 and -5 <= g.baseline <= height + 5]
        layout.words = _words(inside)
        layout.rules = [Rule(r1(r.x0), r1(r.top), r1(r.x1), r1(r.bottom)) for r in player.rules]
        layout.images = [ImageUse(i.ref, r1(i.x0), r1(i.top), r1(i.x1), r1(i.bottom)) for i in player.images]
        layout.links = _links(reader, page.dict, (x0, y1))
        pages.append(layout)
    page_index = {p.number: i + 1 for i, p in enumerate(reader.pages) if p.number is not None}
    tops = {i + 1: _box(p.dict, reader)[3] for i, p in enumerate(reader.pages)}
    return DocumentLayout(pages=pages,
                          outline=_outline(reader, page_index, tops),
                          attachments=_attachments(reader, page_index),
                          info=_info(reader),
                          reader=reader,
                          form_fields=_form_fields(reader))


def _info(reader: PdfReader) -> Dict[str, str]:
    info = reader.resolve(reader.trailer.get("Info"))
    out: Dict[str, str] = {}
    if isinstance(info, dict):
        for key in ("Title", "Author", "Subject", "Creator", "Producer", "CreationDate", "ModDate"):
            value = pdf_string(reader.resolve(info.get(key))).strip()
            if value:
                out[key.lower()] = value
    return out


def _name_tree(reader: PdfReader, node, out: List[Tuple[str, object]], depth: int = 0) -> None:
    node = reader.resolve(node)
    if not isinstance(node, dict) or depth > 20:
        return
    names = reader.resolve(node.get("Names"))
    if isinstance(names, list):
        for i in range(0, len(names) - 1, 2):
            out.append((pdf_string(reader.resolve(names[i])), names[i + 1]))
    for kid in reader.resolve(node.get("Kids")) or []:
        _name_tree(reader, kid, out, depth + 1)


def _outline(reader: PdfReader, page_index: Dict[int, int], tops: Dict[int, float]) -> List[Bookmark]:
    catalog = reader.catalog
    outlines = reader.resolve(catalog.get("Outlines"))
    if not isinstance(outlines, dict):
        return []
    named: Dict[str, object] = {}
    names = reader.resolve(catalog.get("Names"))
    if isinstance(names, dict):
        pairs: List[Tuple[str, object]] = []
        _name_tree(reader, names.get("Dests"), pairs)
        named.update(pairs)
    old_dests = reader.resolve(catalog.get("Dests"))
    if isinstance(old_dests, dict):
        named.update(old_dests)

    def target(item: dict) -> Tuple[Optional[int], Optional[float]]:
        dest = reader.resolve(item.get("Dest"))
        action = reader.resolve(item.get("A"))
        if dest is None and isinstance(action, dict) and action.get("S") == "GoTo":
            dest = reader.resolve(action.get("D"))
        if isinstance(dest, (bytes, str)) and not isinstance(dest, list):
            dest = reader.resolve(named.get(pdf_string(dest) if isinstance(dest, bytes) else str(dest)))
        if isinstance(dest, dict):
            dest = reader.resolve(dest.get("D"))
        if not isinstance(dest, list) or not dest:
            return None, None
        page = page_index.get(dest[0].num) if isinstance(dest[0], Ref) else (
            dest[0] + 1 if isinstance(dest[0], int) else None)
        top = None
        if len(dest) >= 4 and dest[1] == "XYZ" and isinstance(dest[3], (int, float)) and page in tops:
            top = r1(max(0.0, tops[page] - float(dest[3])))
        elif len(dest) >= 3 and dest[1] in ("FitH", "FitBH") and isinstance(dest[2], (int, float)) and page in tops:
            top = r1(max(0.0, tops[page] - float(dest[2])))
        return page, top

    found: List[Bookmark] = []
    seen = set()

    def walk(ref, level: int) -> None:
        while ref is not None and len(found) < 5000:
            key = ref.num if isinstance(ref, Ref) else id(ref)
            if key in seen:
                return
            seen.add(key)
            item = reader.resolve(ref)
            if not isinstance(item, dict):
                return
            page, top = target(item)
            title = re.sub(r"\s+", " ", pdf_string(reader.resolve(item.get("Title")))).strip()
            found.append(Bookmark(title=title, level=level, page=page, top=top))
            if item.get("First") is not None and level < 10:
                walk(item.get("First"), level + 1)
            ref = item.get("Next")

    walk(outlines.get("First"), 1)
    return found


def _file_spec(reader: PdfReader, spec, page: Optional[int]) -> Optional[Attachment]:
    spec = reader.resolve(spec)
    if not isinstance(spec, dict):
        return None
    files = reader.resolve(spec.get("EF"))
    if not isinstance(files, dict):
        return None
    stream = reader.resolve(files.get("UF") or files.get("F"))
    if not isinstance(stream, Stream):
        return None
    name = pdf_string(reader.resolve(spec.get("UF") or spec.get("F"))) or "attachment"
    name = name.replace("\\", "/").rsplit("/", 1)[-1] or "attachment"
    return Attachment(name=name, data=stream.data(), page=page,
                      description=pdf_string(reader.resolve(spec.get("Desc"))))


def _attachments(reader: PdfReader, page_index: Dict[int, int]) -> List[Attachment]:
    found: List[Attachment] = []
    names = reader.resolve(reader.catalog.get("Names"))
    if isinstance(names, dict):
        pairs: List[Tuple[str, object]] = []
        _name_tree(reader, names.get("EmbeddedFiles"), pairs)
        for _, spec in pairs:
            item = _file_spec(reader, spec, None)
            if item:
                found.append(item)
    for index, page in enumerate(reader.pages, start=1):
        for annot in reader.resolve(page.dict.get("Annots")) or []:
            annot = reader.resolve(annot)
            if isinstance(annot, dict) and annot.get("Subtype") == "FileAttachment":
                item = _file_spec(reader, annot.get("FS"), index)
                if item:
                    found.append(item)
    return found


# --- links and form fields (annotations) ------------------------------------------------------

def _rect(reader: PdfReader, value, origin: Tuple[float, float]) -> Optional[Tuple[float, float, float, float]]:
    """A PDF rectangle as (x0, top, x1, bottom) from the top-left corner of the page."""
    value = reader.resolve(value)
    if not isinstance(value, list) or len(value) != 4:
        return None
    try:
        a, b, c, d = (float(reader.resolve(v)) for v in value)
    except (TypeError, ValueError):
        return None
    left, top_y = origin
    x0, x1 = sorted((a, c))
    y0, y1 = sorted((b, d))
    return r1(x0 - left), r1(top_y - y1), r1(x1 - left), r1(top_y - y0)


def _links(reader: PdfReader, page: dict, origin: Tuple[float, float]) -> List[LinkUse]:
    """Web links (URI actions) of a page. Links inside the document (to a page) are left out."""
    found: List[LinkUse] = []
    for annot in reader.resolve(page.get("Annots")) or []:
        annot = reader.resolve(annot)
        if not isinstance(annot, dict) or annot.get("Subtype") != "Link":
            continue
        action = reader.resolve(annot.get("A"))
        if not isinstance(action, dict) or action.get("S") != "URI":
            continue
        uri = pdf_string(reader.resolve(action.get("URI"))).strip()
        box = _rect(reader, annot.get("Rect"), origin)
        if uri and box:
            found.append(LinkUse(uri, *box))
    return found


RADIO, PUSHBUTTON = 1 << 15, 1 << 16


def _form_fields(reader: PdfReader) -> List[FormField]:
    """Every field of the PDF's form, in the order of the form, with its value and place."""
    form = reader.resolve(reader.catalog.get("AcroForm"))
    if not isinstance(form, dict):
        return []
    widget_page: Dict[int, int] = {}            # object number of a widget -> page (1-based)
    origins: Dict[int, Tuple[float, float]] = {}
    for index, page in enumerate(reader.pages, start=1):
        x0, _, _, y1 = _box(page.dict, reader)
        origins[index] = (x0, y1)
        for ref in reader.resolve(page.dict.get("Annots")) or []:
            if isinstance(ref, Ref):
                widget_page[ref.num] = index
    found: List[FormField] = []

    def walk(ref, parent_name: str, inherited: dict, depth: int) -> None:
        node = reader.resolve(ref)
        if not isinstance(node, dict) or depth > 20:
            return
        part = pdf_string(reader.resolve(node.get("T")))
        name = ".".join(p for p in (parent_name, part) if p)
        values = dict(inherited)
        for key in ("FT", "V", "Ff"):
            if key in node:
                values[key] = reader.resolve(node.get(key))
        kids = [k for k in reader.resolve(node.get("Kids")) or []]
        field_kids = [k for k in kids if isinstance(reader.resolve(k), dict) and "T" in reader.resolve(k)]
        if field_kids:
            for kid in field_kids:
                walk(kid, name, values, depth + 1)
            return
        widgets = kids or [ref]                 # a field with its widget merged into it, or its widgets
        page, box = None, None
        for widget in widgets:
            number = widget.num if isinstance(widget, Ref) else None
            if number in widget_page:
                page = widget_page[number]
                box = _rect(reader, reader.resolve(widget).get("Rect"), origins[page])
                break
        found.append(_field(name, values, page, box))

    for ref in reader.resolve(form.get("Fields")) or []:
        walk(ref, "", {}, 0)
    return found


def _field(name: str, values: dict, page: Optional[int], box) -> FormField:
    kind, raw, flags = values.get("FT"), values.get("V"), int(values.get("Ff") or 0)
    if kind == "Btn":
        if flags & PUSHBUTTON:
            return FormField(name, "button", None, None, page, box)
        state = str(raw) if raw is not None else "Off"
        return FormField(name, "radio" if flags & RADIO else "checkbox", state, state != "Off", page, box)
    if kind == "Sig":
        return FormField(name, "signature", "signed" if isinstance(raw, dict) else None, None, page, box)
    if isinstance(raw, list):
        text = "; ".join(pdf_string(v) for v in raw)
    else:
        text = pdf_string(raw) if raw is not None else None
    return FormField(name, "choice" if kind == "Ch" else "text", text, None, page, box)
