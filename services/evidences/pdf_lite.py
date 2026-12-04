"""pdf_lite: read PDFs and copy pages with nothing but Python itself (stand-in for pypdf).

The ING machine has no pypdf and nothing can be installed there, so the parts of KCT that
read PDFs fall back to this module. Use pdf_classes() to get pypdf when it is installed and
these classes when it is not:

    from services.evidences.pdf_lite import pdf_classes
    PdfReader, PdfWriter = pdf_classes()

    reader = PdfReader(io.BytesIO(data))      # bytes, a path, or a binary stream
    len(reader.pages)
    reader.pages[0].extract_text()
    writer = PdfWriter()
    writer.add_page(reader.pages[3])          # a copy of the page with everything it uses
    writer.write(buffer)

Same names as pypdf, for the calls KCT makes. How it works:
    reading   every "N 0 obj ... endobj" in the file is read, objects packed in object
              streams (PDF 1.5) too; a later copy of an object wins (incremental updates).
              The xref table is not needed, so slightly damaged files still open.
    pages     the page tree from the catalog; Resources, MediaBox, CropBox and Rotate are
              inherited from parent nodes as the PDF rules say.
    writing   a new file with the chosen pages and every object they point to; streams are
              copied as they are (still compressed).
    text      the page's content streams (and forms they draw), decoded with the font's
              ToUnicode map, or its WinAnsi / Differences encoding. Lines break where the
              text moves down.
Limits: encrypted PDFs raise PdfLiteError; LZW and image filters are not decoded (that text
is skipped); text in fonts without a ToUnicode map and with a custom 2-byte encoding comes
out wrong (rare, and scans have no text at all).
"""
from __future__ import annotations

import io
import re
import zlib
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union


class PdfLiteError(ValueError):
    pass


def pdf_classes():
    """(PdfReader, PdfWriter): pypdf's when it is installed, else this module's."""
    try:
        from pypdf import PdfReader as Reader, PdfWriter as Writer

        return Reader, Writer
    except ImportError:
        return PdfReader, PdfWriter


# --- objects ------------------------------------------------------------------------------

class Name(str):
    pass


class Op(str):
    """An operator in a content stream (Tj, Td, ...), as opposed to a /Name."""


class Ref:
    __slots__ = ("num", "gen")

    def __init__(self, num: int, gen: int = 0) -> None:
        self.num, self.gen = num, gen

    def __eq__(self, other) -> bool:
        return isinstance(other, Ref) and other.num == self.num

    def __hash__(self) -> int:
        return hash(self.num)


class Stream:
    __slots__ = ("dict", "raw")

    def __init__(self, dictionary: dict, raw: bytes) -> None:
        self.dict, self.raw = dictionary, raw

    def data(self) -> bytes:
        """The stream decoded (FlateDecode, ASCIIHex, ASCII85); raw when the filter is unknown."""
        data = self.raw
        filters = self.dict.get("Filter")
        filters = filters if isinstance(filters, list) else [filters] if filters else []
        params = self.dict.get("DecodeParms")
        params = params if isinstance(params, list) else [params] * max(1, len(filters))
        for index, name in enumerate(filters):
            if name in ("FlateDecode", "Fl"):
                try:
                    data = zlib.decompress(data)
                except zlib.error:
                    data = zlib.decompressobj().decompress(data)    # a truncated stream: keep what reads
                param = params[index] if index < len(params) else None
                if isinstance(param, dict) and int(param.get("Predictor", 1)) >= 10:
                    data = _png_unpredict(data, int(param.get("Columns", 1)))
            elif name in ("ASCIIHexDecode", "AHx"):
                hexa = re.sub(rb"[^0-9A-Fa-f]", b"", data.split(b">")[0])
                data = bytes.fromhex((hexa + b"0" * (len(hexa) % 2)).decode())
            elif name in ("ASCII85Decode", "A85"):
                import base64

                data = base64.a85decode(data.strip().split(b"~>")[0].lstrip(b"<~"), adobe=False)
            else:
                return data
        return data


def _png_unpredict(data: bytes, columns: int) -> bytes:
    """Undo PNG predictors (used by xref streams)."""
    row_len = columns + 1
    out, previous = bytearray(), bytearray(columns)
    for start in range(0, len(data), row_len):
        kind, row = data[start], bytearray(data[start + 1:start + row_len])
        for i in range(len(row)):
            left = row[i - 1] if i else 0
            up = previous[i] if i < len(previous) else 0
            if kind == 1:
                row[i] = (row[i] + left) & 255
            elif kind == 2:
                row[i] = (row[i] + up) & 255
            elif kind == 3:
                row[i] = (row[i] + (left + up) // 2) & 255
            elif kind == 4:
                corner = previous[i - 1] if i else 0
                p = left + up - corner
                pa, pb, pc = abs(p - left), abs(p - up), abs(p - corner)
                row[i] = (row[i] + (left if pa <= pb and pa <= pc else up if pb <= pc else corner)) & 255
        out += row
        previous = row
    return bytes(out)


# --- parsing ------------------------------------------------------------------------------

WHITE = b" \t\r\n\f\x00"
DELIM = b"()<>[]{}/%"


class _Parser:
    def __init__(self, data: bytes, pos: int = 0) -> None:
        self.data, self.pos = data, pos

    def skip(self) -> None:
        data, n = self.data, len(self.data)
        while self.pos < n:
            c = data[self.pos]
            if c in WHITE:
                self.pos += 1
            elif c == 37:                                   # % comment
                end = data.find(b"\n", self.pos)
                self.pos = n if end < 0 else end + 1
            else:
                break

    def token(self) -> bytes:
        self.skip()
        data, start = self.data, self.pos
        while self.pos < len(data) and data[self.pos] not in WHITE and data[self.pos] not in DELIM:
            self.pos += 1
        return data[start:self.pos]

    def value(self):
        self.skip()
        data = self.data
        if self.pos >= len(data):
            raise PdfLiteError("unexpected end of PDF")
        c = data[self.pos:self.pos + 1]
        if c == b"/":
            self.pos += 1
            start = self.pos
            while self.pos < len(data) and data[self.pos] not in WHITE and data[self.pos] not in DELIM:
                self.pos += 1
            raw = data[start:self.pos]
            return Name(re.sub(rb"#([0-9A-Fa-f]{2})", lambda m: bytes([int(m.group(1), 16)]), raw)
                        .decode("latin-1"))
        if data.startswith(b"<<", self.pos):
            self.pos += 2
            result = {}
            while True:
                self.skip()
                if data.startswith(b">>", self.pos):
                    self.pos += 2
                    break
                key = self.value()
                result[str(key)] = self.value()
            return self._maybe_stream(result)
        if c == b"[":
            self.pos += 1
            items = []
            while True:
                self.skip()
                if data.startswith(b"]", self.pos):
                    self.pos += 1
                    return items
                items.append(self.value())
        if c == b"(":
            return self._literal()
        if c == b"<":
            end = data.find(b">", self.pos)
            hexa = re.sub(rb"[^0-9A-Fa-f]", b"", data[self.pos + 1:end])
            self.pos = end + 1
            return bytes.fromhex((hexa + b"0" * (len(hexa) % 2)).decode())
        word = self.token()
        if not word:
            self.pos += 1
            return None
        if re.fullmatch(rb"[+-]?\d+", word):
            # "12 0 R" is a reference
            save = self.pos
            second = self.token()
            if re.fullmatch(rb"\d+", second):
                third = self.token()
                if third == b"R":
                    return Ref(int(word), int(second))
            self.pos = save
            return int(word)
        if re.fullmatch(rb"[+-]?(\d+\.?\d*|\.\d+)", word):
            return float(word)
        if word == b"true":
            return True
        if word == b"false":
            return False
        if word == b"null":
            return None
        return Op(word.decode("latin-1"))                 # an operator, when parsing content

    def _literal(self) -> bytes:
        data, out, depth = self.data, bytearray(), 0
        self.pos += 1
        escapes = {ord("n"): 10, ord("r"): 13, ord("t"): 9, ord("b"): 8, ord("f"): 12}
        while self.pos < len(data):
            c = data[self.pos]
            if c == 92:                                     # backslash
                self.pos += 1
                e = data[self.pos]
                if e in escapes:
                    out.append(escapes[e])
                elif 48 <= e <= 55:                          # octal
                    digits = data[self.pos:self.pos + 3]
                    m = re.match(rb"[0-7]{1,3}", digits)
                    out.append(int(m.group(0), 8) & 255)
                    self.pos += len(m.group(0)) - 1
                elif e in (10, 13):                          # line continuation
                    if e == 13 and data[self.pos + 1:self.pos + 2] == b"\n":
                        self.pos += 1
                else:
                    out.append(e)
            elif c == 40:
                depth += 1
                out.append(c)
            elif c == 41:
                if depth == 0:
                    self.pos += 1
                    return bytes(out)
                depth -= 1
                out.append(c)
            else:
                out.append(c)
            self.pos += 1
        return bytes(out)

    def _maybe_stream(self, dictionary: dict):
        data = self.data
        save = self.pos
        self.skip()
        if not data.startswith(b"stream", self.pos):
            self.pos = save
            return dictionary
        start = self.pos + 6
        if data[start:start + 2] == b"\r\n":
            start += 2
        elif data[start:start + 1] in (b"\n", b"\r"):
            start += 1
        length = dictionary.get("Length")
        end = -1
        if isinstance(length, int) and data[start + length:start + length + 30].lstrip().startswith(b"endstream"):
            end = start + length
        if end < 0:                                         # Length is a reference or wrong: find the end
            end = data.find(b"endstream", start)
            if end < 0:
                raise PdfLiteError("stream without endstream")
            while end > start and data[end - 1:end] in (b"\n", b"\r"):
                end -= 1
        self.pos = data.find(b"endstream", end) + 9
        return Stream(dictionary, data[start:end])


OBJECT = re.compile(rb"(?<![0-9])(\d+)\s+(\d+)\s+obj\b")


# --- reader -------------------------------------------------------------------------------

class PdfReader:
    def __init__(self, source: Union[bytes, str, Path, io.IOBase]) -> None:
        if isinstance(source, (str, Path)):
            data = Path(source).read_bytes()
        elif isinstance(source, (bytes, bytearray)):
            data = bytes(source)
        else:
            data = source.read()
        if not data.lstrip()[:5].startswith(b"%PDF"):
            raise PdfLiteError("not a PDF file")
        self.objects: Dict[int, object] = {}
        self._read_objects(data)
        self.trailer = self._trailer(data)
        if "Encrypt" in self.trailer:
            raise PdfLiteError("encrypted PDFs are not supported")
        self.pages = [Page(self, d, number) for number, d in self._page_dicts()]

    # objects

    def _read_objects(self, data: bytes) -> None:
        for match in OBJECT.finditer(data):
            try:
                value = _Parser(data, match.end()).value()
            except Exception:
                continue
            self.objects[int(match.group(1))] = value
        for value in list(self.objects.values()):
            if isinstance(value, Stream) and value.dict.get("Type") == "ObjStm":
                self._unpack(value)

    def _unpack(self, stream: Stream) -> None:
        try:
            data = stream.data()
            count, first = int(stream.dict["N"]), int(stream.dict["First"])
            numbers = [int(x) for x in data[:first].split()]
            for index in range(count):
                num, offset = numbers[2 * index], numbers[2 * index + 1]
                self.objects.setdefault(num, _Parser(data, first + offset).value())
        except Exception:
            pass

    def resolve(self, value):
        seen = 0
        while isinstance(value, Ref) and seen < 50:
            value = self.objects.get(value.num)
            seen += 1
        return value

    def _trailer(self, data: bytes) -> dict:
        trailer: dict = {}
        for match in re.finditer(rb"trailer\s*<<", data):
            try:
                trailer.update(_Parser(data, match.start() + 7).value())
            except Exception:
                pass
        for value in self.objects.values():                 # xref streams carry the trailer
            if isinstance(value, Stream) and value.dict.get("Type") == "XRef":
                trailer.update({k: v for k, v in value.dict.items() if k in ("Root", "Encrypt", "Info")})
        if "Root" not in trailer:
            for num, value in self.objects.items():
                if isinstance(value, dict) and value.get("Type") == "Catalog":
                    trailer["Root"] = Ref(num)
        return trailer

    # pages

    @property
    def catalog(self) -> dict:
        catalog = self.resolve(self.trailer.get("Root"))
        if not isinstance(catalog, dict):
            raise PdfLiteError("no catalog in the PDF")
        return catalog

    def _page_dicts(self) -> List[Tuple[Optional[int], dict]]:
        pages: List[Tuple[Optional[int], dict]] = []
        self._walk(self.catalog.get("Pages"), {}, pages, set())
        return pages

    def _walk(self, node_ref, inherited: dict, out: list, seen: set) -> None:
        if isinstance(node_ref, Ref):
            if node_ref.num in seen:
                return
            seen.add(node_ref.num)
        node = self.resolve(node_ref)
        if not isinstance(node, dict):
            return
        attrs = dict(inherited)
        for key in ("Resources", "MediaBox", "CropBox", "Rotate"):
            if key in node:
                attrs[key] = node[key]
        if node.get("Type") == "Pages" or "Kids" in node:
            for kid in self.resolve(node.get("Kids")) or []:
                self._walk(kid, attrs, out, seen)
        else:
            page = dict(node)
            for key, value in attrs.items():
                page.setdefault(key, value)
            out.append((node_ref.num if isinstance(node_ref, Ref) else None, page))


class Page:
    def __init__(self, reader: PdfReader, dictionary: dict, number: Optional[int] = None) -> None:
        self.reader, self.dict = reader, dictionary
        self.number = number            # the page's object number (bookmarks point to it)

    def extract_text(self) -> str:
        return _PageText(self.reader).run(self.dict)


# --- writer -------------------------------------------------------------------------------

class PdfWriter:
    def __init__(self) -> None:
        self._pages: List[Page] = []

    def add_page(self, page: Page) -> Page:
        self._pages.append(page)
        return page

    def write(self, target: Union[str, Path, io.IOBase]) -> None:
        data = self._build()
        if isinstance(target, (str, Path)):
            Path(target).write_bytes(data)
        else:
            target.write(data)

    def _build(self) -> bytes:
        numbers: Dict[Tuple[int, int], int] = {}          # (reader id, old number) -> new number
        bodies: Dict[int, object] = {}
        next_number = [3]                                   # 1 catalog, 2 page tree

        def copy(value, reader):
            if isinstance(value, Ref):
                key = (id(reader), value.num)
                if key not in numbers:
                    numbers[key] = next_number[0]
                    next_number[0] += 1
                    bodies[numbers[key]] = copy(reader.objects.get(value.num), reader)
                return Ref(numbers[key])
            if isinstance(value, Stream):
                return Stream(copy(value.dict, reader), value.raw)
            if isinstance(value, dict):
                return {k: copy(v, reader) for k, v in value.items() if k != "Parent"}
            if isinstance(value, list):
                return [copy(v, reader) for v in value]
            return value

        kids = []
        for page in self._pages:
            number = next_number[0]
            next_number[0] += 1
            body = copy(page.dict, page.reader)
            body["Parent"] = Ref(2)
            body["Type"] = Name("Page")
            body.pop("Annots", None)                        # links point into the old file
            bodies[number] = body
            kids.append(Ref(number))
        bodies[1] = {"Type": Name("Catalog"), "Pages": Ref(2)}
        bodies[2] = {"Type": Name("Pages"), "Kids": kids, "Count": len(kids)}

        out = bytearray(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
        offsets = {}
        for number in sorted(bodies):
            offsets[number] = len(out)
            out += f"{number} 0 obj\n".encode() + _serialise(bodies[number]) + b"\nendobj\n"
        xref = len(out)
        size = max(bodies) + 1
        out += f"xref\n0 {size}\n0000000000 65535 f \n".encode()
        for number in range(1, size):
            out += (f"{offsets[number]:010d} 00000 n \n" if number in offsets else "0000000000 65535 f \n").encode()
        out += f"trailer\n<< /Size {size} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
        return bytes(out)


def _serialise(value) -> bytes:
    if isinstance(value, Stream):
        dictionary = dict(value.dict)
        dictionary["Length"] = len(value.raw)
        return _serialise(dictionary) + b"\nstream\n" + value.raw + b"\nendstream"
    if isinstance(value, Name):
        return b"/" + re.sub(r"[^!-~]|[()<>\[\]{}/%#]", lambda m: f"#{ord(m.group(0)):02X}", value).encode("latin-1")
    if isinstance(value, Ref):
        return f"{value.num} 0 R".encode()
    if isinstance(value, dict):
        return b"<<" + b" ".join(_serialise(Name(k)) + b" " + _serialise(v) for k, v in value.items()) + b">>"
    if isinstance(value, list):
        return b"[" + b" ".join(_serialise(v) for v in value) + b"]"
    if isinstance(value, bool):
        return b"true" if value else b"false"
    if value is None:
        return b"null"
    if isinstance(value, int):
        return str(value).encode()
    if isinstance(value, float):
        return (f"{value:.6f}".rstrip("0").rstrip(".") or "0").encode()
    if isinstance(value, bytes):
        return b"<" + value.hex().encode() + b">"
    return str(value).encode("latin-1", "replace")


# --- text ---------------------------------------------------------------------------------

def _winansi() -> Dict[int, str]:
    table = {i: bytes([i]).decode("cp1252", "replace") for i in range(256)}
    for code in (0x81, 0x8D, 0x8F, 0x90, 0x9D):
        table[code] = ""
    return table


WINANSI = _winansi()
# Glyph names used in /Differences, beyond single letters (enough for European text).
GLYPHS = {"space": " ", "quotesingle": "'", "quoteright": "’", "quoteleft": "‘", "quotedbl": '"',
          "quotedblleft": "“", "quotedblright": "”", "endash": "–", "emdash": "—",
          "bullet": "•", "hyphen": "-", "period": ".", "comma": ",", "colon": ":", "semicolon": ";",
          "parenleft": "(", "parenright": ")", "slash": "/", "underscore": "_", "equal": "=", "plus": "+",
          "percent": "%", "ampersand": "&", "at": "@", "numbersign": "#", "dollar": "$", "Euro": "€",
          "zero": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6",
          "seven": "7", "eight": "8", "nine": "9", "question": "?", "exclam": "!", "asterisk": "*",
          "bracketleft": "[", "bracketright": "]", "less": "<", "greater": ">", "fi": "fi", "fl": "fl"}


def _glyph(name: str) -> str:
    if name in GLYPHS:
        return GLYPHS[name]
    if len(name) == 1:
        return name
    match = re.fullmatch(r"uni([0-9A-Fa-f]{4})", name)
    if match:
        return chr(int(match.group(1), 16))
    import unicodedata

    base = re.sub(r"(caron|acute|grave|circumflex|dieresis|ring|cedilla|tilde)$", "", name)
    accent = name[len(base):]
    words = {"caron": "WITH CARON", "acute": "WITH ACUTE", "grave": "WITH GRAVE", "circumflex": "WITH CIRCUMFLEX",
             "dieresis": "WITH DIAERESIS", "ring": "WITH RING ABOVE", "cedilla": "WITH CEDILLA", "tilde": "WITH TILDE"}
    if accent and len(base) == 1:
        case = "CAPITAL" if base.isupper() else "SMALL"
        try:
            return unicodedata.lookup(f"LATIN {case} LETTER {base.upper()} {words[accent]}")
        except KeyError:
            return ""
    return ""


class _Font:
    def __init__(self, reader: PdfReader, font: dict) -> None:
        self.two_byte = font.get("Subtype") == "Type0"
        self.map: Dict[int, str] = {}
        to_unicode = reader.resolve(font.get("ToUnicode"))
        if isinstance(to_unicode, Stream):
            self._cmap(to_unicode.data())
        self.base: Dict[int, str] = {} if self.two_byte else dict(WINANSI)
        encoding = reader.resolve(font.get("Encoding"))
        base_name = encoding.get("BaseEncoding") if isinstance(encoding, dict) else encoding
        if base_name == "MacRomanEncoding" and not self.two_byte:
            self.base = {i: bytes([i]).decode("mac_roman") for i in range(256)}
        if isinstance(encoding, dict):
            code = 0
            for item in reader.resolve(encoding.get("Differences")) or []:
                if isinstance(item, int):
                    code = item
                elif isinstance(item, str):
                    self.base[code] = _glyph(item)
                    code += 1

    def _cmap(self, data: bytes) -> None:
        text = data.decode("latin-1")

        def unicode(hexa: str) -> str:
            raw = bytes.fromhex(hexa)
            try:
                return raw.decode("utf-16-be")
            except UnicodeDecodeError:
                return ""

        for block in re.findall(r"beginbfchar(.*?)endbfchar", text, re.S):
            for src, dst in re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]*)>", block):
                self.map[int(src, 16)] = unicode(dst)
                self.two_byte = self.two_byte or len(src) == 4
        for block in re.findall(r"beginbfrange(.*?)endbfrange", text, re.S):
            for src1, src2, rest in re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*(\[[^\]]*\]|<[0-9A-Fa-f]+>)",
                                               block):
                first, last = int(src1, 16), int(src2, 16)
                self.two_byte = self.two_byte or len(src1) == 4
                if rest.startswith("["):
                    for offset, dst in enumerate(re.findall(r"<([0-9A-Fa-f]+)>", rest)):
                        self.map[first + offset] = unicode(dst)
                else:
                    start = int(rest[1:-1], 16)
                    width = len(rest) - 2
                    for code in range(first, min(last, first + 65535) + 1):
                        self.map[code] = unicode(f"{start + code - first:0{width}X}")

    def decode(self, raw: bytes) -> str:
        if self.two_byte:
            codes = [int.from_bytes(raw[i:i + 2], "big") for i in range(0, len(raw) - 1, 2)]
        else:
            codes = list(raw)
        return "".join(self.map.get(c, self.base.get(c, "")) for c in codes)


class _PageText:
    def __init__(self, reader: PdfReader) -> None:
        self.reader = reader
        self.parts: List[str] = []
        self.fonts: Dict[int, _Font] = {}
        self.y: Optional[float] = None

    def run(self, page: dict) -> str:
        contents = self.reader.resolve(page.get("Contents"))
        streams = contents if isinstance(contents, list) else [contents]
        data = b"\n".join(s.data() for s in (self.reader.resolve(x) for x in streams) if isinstance(s, Stream))
        self._content(data, self.reader.resolve(page.get("Resources")) or {}, depth=0)
        text = "".join(self.parts)
        return "\n".join(line.rstrip() for line in text.split("\n")).strip("\n")

    def _font(self, resources: dict, name: str) -> Optional[_Font]:
        fonts = self.reader.resolve(resources.get("Font")) or {}
        ref = fonts.get(name)
        font = self.reader.resolve(ref)
        if not isinstance(font, dict):
            return None
        key = ref.num if isinstance(ref, Ref) else id(font)
        if key not in self.fonts:
            self.fonts[key] = _Font(self.reader, font)
        return self.fonts[key]

    def _move(self, y: Optional[float]) -> None:
        if y is None:
            return
        if self.y is not None and abs(y - self.y) > 1 and self.parts and not self.parts[-1].endswith("\n"):
            self.parts.append("\n")
        self.y = y

    def _content(self, data: bytes, resources: dict, depth: int) -> None:
        parser, operands, font = _Parser(data), [], None
        line_y, leading = 0.0, 0.0
        while True:
            parser.skip()
            if parser.pos >= len(data):
                break
            if data.startswith(b"BI", parser.pos) and data[parser.pos + 2:parser.pos + 3] in WHITE:
                end = data.find(b"EI", parser.pos)                 # inline image: skip it
                parser.pos = len(data) if end < 0 else end + 2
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
            if op == "Tf" and len(operands) >= 2:
                font = self._font(resources, str(operands[-2]))
            elif op == "BT":
                line_y = 0.0
            elif op == "Tm" and len(operands) >= 6:
                line_y = float(operands[5])
                self._move(line_y)
            elif op in ("Td", "TD") and len(operands) >= 2:
                if op == "TD":
                    leading = -float(operands[1])
                line_y += float(operands[1])
                self._move(line_y)
            elif op == "TL" and operands:
                leading = float(operands[-1])
            elif op in ("T*", "'", '"'):
                line_y -= leading or 12
                self._move(line_y)
                if op != "T*" and operands and isinstance(operands[-1], bytes) and font:
                    self.parts.append(font.decode(operands[-1]))
            elif op == "Tj" and operands and isinstance(operands[-1], bytes) and font:
                self.parts.append(font.decode(operands[-1]))
            elif op == "TJ" and operands and isinstance(operands[-1], list) and font:
                for item in operands[-1]:
                    if isinstance(item, bytes):
                        self.parts.append(font.decode(item))
                    elif isinstance(item, (int, float)) and item < -200:
                        self.parts.append(" ")               # a big gap between words
            elif op == "ET":
                if self.parts and not self.parts[-1].endswith((" ", "\n")):
                    self.parts.append(" ")
            elif op == "Do" and operands and depth < 5:
                xobjects = self.reader.resolve(resources.get("XObject")) or {}
                form = self.reader.resolve(xobjects.get(str(operands[-1])))
                if isinstance(form, Stream) and form.dict.get("Subtype") == "Form":
                    inner = self.reader.resolve(form.dict.get("Resources")) or resources
                    self._content(form.data(), inner, depth + 1)
            operands = []
