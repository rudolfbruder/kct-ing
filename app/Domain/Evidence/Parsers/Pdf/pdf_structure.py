"""PDF to structure: sections, paragraphs, tables and pictures, with the exact text of the file.

    result = PdfStructure().parse(pdf_bytes, "EV-03.pdf")
    result.document          the JSON-ready dict (see docs/contracts/evidence_structure.v1.md)
    result.assets            {"images/p4_1.png": bytes, "attachments/1_list.pdf": bytes, ...}

No AI and no randomness: the same file always gives the same JSON. The steps, per page:

1. Words and lines      app/Domain/Evidence/Parsers/Pdf/pdf_layout.py gives every word with its position,
                        size and boldness; words on the same baseline become a line.
2. Repeated lines       a line at the same place near the top or bottom of most pages (a
                        running header, "Page 3 of 9") is listed once in "repeated_lines" and
                        left out of the sections.
3. Ruled tables         drawn horizontal and vertical lines that cross form a grid; each cell
                        gets the words inside it (a cell may hold several lines of text).
4. Aligned tables       lines of text with the same empty gaps between columns (a system
                        export without borders). A line with nothing in the first column
                        continues the row above (a wrapped cell).
5. Headings             lines in bigger letters than the body text, or short lines all in bold.
6. Paragraphs           the remaining lines, split where the gap between lines is large.
7. Tables over pages    a table at the end of a page and one with the same columns at the top
                        of the next page become one table; a repeated header row is dropped.
8. Sections             from the PDF's bookmarks when it has them, else from the headings,
                        else one section per page. Each section is a key in "sections".

The table rules guess from the layout, so an unusual table can come out with columns split
or joined. The text in the cells is always the text of the file.
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Dict, List, Optional, Sequence, Tuple

from app.Domain.Evidence.Parsers.Pdf.pdf_images import image_file
from app.Domain.Evidence.Parsers.Pdf.pdf_layout import (Bookmark, DocumentLayout, PageLayout, Rule, Word, r1, read_layout)

SCHEMA = "kct.evidence-structure/1"
PARSER = "kct-pdf-structure/1"
MAX_DEPTH = 3                                   # attachments inside attachments inside ...


@dataclass
class StructureResult:
    document: dict
    assets: Dict[str, bytes] = field(default_factory=dict)


# --- lines ----------------------------------------------------------------------------------

@dataclass
class Line:
    page: int
    words: List[Word]

    @property
    def text(self) -> str:
        return " ".join(w.text for w in self.words)

    @property
    def top(self) -> float:
        return min(w.top for w in self.words)

    @property
    def bottom(self) -> float:
        return max(w.bottom for w in self.words)

    @property
    def x0(self) -> float:
        return min(w.x0 for w in self.words)

    @property
    def x1(self) -> float:
        return max(w.x1 for w in self.words)

    @property
    def size(self) -> float:
        sizes: Dict[float, int] = {}
        for w in self.words:
            sizes[w.size] = sizes.get(w.size, 0) + len(w.text)
        return max(sizes.items(), key=lambda item: (item[1], item[0]))[0]

    @property
    def bold(self) -> bool:
        return all(w.bold for w in self.words)

    def segments(self) -> List[List[Word]]:
        """Groups of words separated by a gap wider than the letter size (table columns)."""
        groups: List[List[Word]] = []
        for word in self.words:
            if groups and word.x0 - groups[-1][-1].x1 <= max(word.size, groups[-1][-1].size) * 1.0:
                groups[-1].append(word)
            else:
                groups.append([word])
        return groups


def make_lines(words: Sequence[Word], page: int) -> List[Line]:
    lines: List[Line] = []
    for word in sorted(words, key=lambda w: (w.bottom, w.x0)):
        if lines and abs(lines[-1].words[0].bottom - word.bottom) <= max(1.0, 0.3 * word.size):
            lines[-1].words.append(word)
        else:
            lines.append(Line(page, [word]))
    for line in lines:
        line.words.sort(key=lambda w: w.x0)
    lines.sort(key=lambda l: (l.top, l.x0))
    return lines


def _plain(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def bbox(x0: float, top: float, x1: float, bottom: float) -> List[float]:
    return [r1(x0), r1(top), r1(x1), r1(bottom)]


# --- blocks (before they get their ids) -----------------------------------------------------

@dataclass
class Block:
    kind: str                       # paragraph, table, image, heading
    page: int
    top: float
    x0: float
    data: dict
    level: int = 0                  # headings only
    title: str = ""                 # headings only
    pages: List[int] = field(default_factory=list)


# --- ruled tables (A) ----------------------------------------------------------------------

def _merge_rules(rules: List[Rule], horizontal: bool) -> List[Rule]:
    if horizontal:
        items = sorted(rules, key=lambda r: (r.top, r.x0))
    else:
        items = sorted(rules, key=lambda r: (r.x0, r.top))
    merged: List[Rule] = []
    for rule in items:
        if merged:
            last = merged[-1]
            if horizontal and abs(last.top - rule.top) <= 1.5 and rule.x0 <= last.x1 + 2:
                last.x1 = max(last.x1, rule.x1)
                continue
            if not horizontal and abs(last.x0 - rule.x0) <= 1.5 and rule.top <= last.bottom + 2:
                last.bottom = max(last.bottom, rule.bottom)
                continue
        merged.append(Rule(rule.x0, rule.top, rule.x1, rule.bottom))
    return merged


def _cluster(values: List[float], tolerance: float = 2.0) -> List[float]:
    out: List[float] = []
    for value in sorted(values):
        if out and value - out[-1] <= tolerance:
            continue
        out.append(value)
    return out


@dataclass
class Grid:
    xs: List[float]
    ys: List[float]

    @property
    def box(self) -> Tuple[float, float, float, float]:
        return self.xs[0], self.ys[0], self.xs[-1], self.ys[-1]

    def contains(self, word: Word) -> bool:
        x0, top, x1, bottom = self.box
        return x0 - 1 <= word.middle_x <= x1 + 1 and top - 1 <= word.middle_y <= bottom + 1


def find_grids(rules: List[Rule]) -> List[Grid]:
    horizontals = _merge_rules([r for r in rules if r.horizontal and r.x1 - r.x0 >= 3], True)
    verticals = _merge_rules([r for r in rules if not r.horizontal and r.bottom - r.top >= 3], False)
    items = horizontals + verticals
    parent = list(range(len(items)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, h in enumerate(horizontals):
        for j, v in enumerate(verticals, start=len(horizontals)):
            if h.x0 - 2 <= v.x0 <= h.x1 + 2 and v.top - 2 <= h.top <= v.bottom + 2:
                parent[find(i)] = find(j)
    groups: Dict[int, List[Rule]] = {}
    for i, item in enumerate(items):
        groups.setdefault(find(i), []).append(item)
    grids = []
    for members in groups.values():
        hs = [m for m in members if m.horizontal]
        vs = [m for m in members if not m.horizontal]
        ys = [y for y in _cluster([h.top for h in hs]) ]
        xs = [x for x in _cluster([v.x0 for v in vs])]
        if len(xs) >= 3 and len(ys) >= 2:          # at least two columns: a box around text is no table
            grids.append(Grid(xs=xs, ys=ys))
    grids.sort(key=lambda g: (g.ys[0], g.xs[0]))
    return grids


def _cell_text(words: List[Word]) -> str:
    lines = make_lines(words, 0)
    return " ".join(line.text for line in lines)


def _band(value: float, edges: List[float]) -> int:
    for index in range(len(edges) - 1):
        if edges[index] - 1 <= value <= edges[index + 1] + 1 and value <= edges[index + 1]:
            return index
    return min(range(len(edges) - 1), key=lambda i: abs((edges[i] + edges[i + 1]) / 2 - value))


def grid_table(grid: Grid, words: List[Word]) -> Optional[dict]:
    xs = [x for i, x in enumerate(grid.xs) if i == 0 or x - grid.xs[i - 1] >= 3]
    ys = [y for i, y in enumerate(grid.ys) if i == 0 or y - grid.ys[i - 1] >= 3]
    if len(xs) < 3 or len(ys) < 2:
        return None
    cells: Dict[Tuple[int, int], List[Word]] = {}
    for word in words:
        cells.setdefault((_band(word.middle_y, ys), _band(word.middle_x, xs)), []).append(word)
    rows, bold = [], []
    for r in range(len(ys) - 1):
        row = [_cell_text(cells.get((r, c), [])) for c in range(len(xs) - 1)]
        if any(row):
            rows.append(row)
            bold.append(all(w.bold for c in range(len(xs) - 1) for w in cells.get((r, c), [])))
    if not rows:
        return None
    return {"columns": len(xs) - 1, "rows": rows, "column_edges": [r1(x) for x in xs],
            "bbox": bbox(*grid.box), "detected_by": "ruled_grid", "bold_rows": bold}


# --- aligned tables (B, D) -----------------------------------------------------------------

def _columns(lines: List[Line]) -> List[Tuple[float, float]]:
    """Column ranges: x ranges covered by the text of (nearly) every multi-column line."""
    multi = [l for l in lines if len(l.segments()) >= 2]
    if not multi:
        return []
    left = int(min(l.x0 for l in multi))
    right = int(max(l.x1 for l in multi)) + 1
    cover = [0] * (right - left + 1)
    for line in multi:
        for segment in line.segments():
            for x in range(int(segment[0].x0) - left, int(segment[-1].x1) - left + 1):
                cover[x] += 1
    allowed = len(multi) // 10                  # a few lines may cross a gap (a long value)
    columns: List[Tuple[float, float]] = []
    start = None
    for x, count in enumerate(cover):
        if count > allowed and start is None:
            start = x
        elif count <= allowed and start is not None:
            columns.append((left + start, left + x))
            start = None
    if start is not None:
        columns.append((left + start, right))
    return columns


def _column_of(word: Word, columns: List[Tuple[float, float]]) -> int:
    for index, (x0, x1) in enumerate(columns):
        if x0 - 1 <= word.middle_x <= x1 + 1:
            return index
    return min(range(len(columns)), key=lambda i: min(abs(columns[i][0] - word.middle_x),
                                                       abs(columns[i][1] - word.middle_x)))


def aligned_table(lines: List[Line]) -> Optional[dict]:
    columns = _columns(lines)
    if len(columns) < 2:
        return None
    rows: List[List[List[str]]] = []
    bold: List[bool] = []
    for line in lines:
        cells: List[List[str]] = [[] for _ in columns]
        for word in line.words:
            cells[_column_of(word, columns)].append(word.text)
        filled = [i for i, c in enumerate(cells) if c]
        if rows and (0 not in filled or len(filled) == 1):          # a wrapped cell: continues the row
            for i in filled:
                rows[-1][i].extend(cells[i])
            bold[-1] = bold[-1] and line.bold
        else:
            rows.append(cells)
            bold.append(line.bold)
    if len(rows) < 2:
        return None
    flat = [[" ".join(cell) for cell in row] for row in rows]
    x0 = min(l.x0 for l in lines)
    return {"columns": len(columns), "rows": flat,
            "column_edges": [r1(c[0]) for c in columns] + [r1(columns[-1][1])],
            "bbox": bbox(x0, lines[0].top, max(l.x1 for l in lines), lines[-1].bottom),
            "detected_by": "aligned_columns", "bold_rows": bold}


def find_aligned_tables(lines: List[Line]) -> List[Tuple[int, int, dict]]:
    """(first line index, last line index, table) for runs of lines that form a table."""
    found = []
    index = 0
    while index < len(lines):
        if len(lines[index].segments()) < 2:
            index += 1
            continue
        end = index
        cursor = index + 1
        while cursor < len(lines):
            previous, line = lines[cursor - 1], lines[cursor]
            if line.top - previous.bottom > 1.2 * max(previous.size, line.size):
                break
            if len(line.segments()) >= 2:
                end = cursor
            elif not _inside_columns(line, lines[index:cursor]):
                break
            cursor += 1
        run = lines[index:end + 1]
        table = aligned_table(run) if sum(len(l.segments()) >= 2 for l in run) >= 2 else None
        if table:
            found.append((index, end, table))
            index = end + 1
        else:
            index += 1
    return found


def _inside_columns(line: Line, before: List[Line]) -> bool:
    """A one-piece line that starts where a column of the lines above starts (wrapped text)."""
    starts = {round(segment[0].x0) for l in before for segment in l.segments()[1:]}
    return any(abs(line.x0 - s) <= 3 for s in starts)


# --- headings ------------------------------------------------------------------------------

def body_size(lines: List[Line]) -> float:
    sizes: Dict[float, int] = {}
    for line in lines:
        for word in line.words:
            key = round(word.size * 2) / 2
            sizes[key] = sizes.get(key, 0) + len(word.text)
    return max(sizes.items(), key=lambda item: (item[1], -item[0]))[0] if sizes else 10.0


def heading_style(line: Line, body: float) -> Optional[Tuple[float, bool]]:
    text = line.text.strip()
    if not re.search(r"[A-Za-z]", text) or len(text) > 150:
        return None
    if line.size >= body * 1.15:
        return round(line.size * 2) / 2, line.bold
    if line.bold and line.size >= body * 0.95 and len(text) <= 100 and not text.endswith((":", ".", ",")):
        if len(line.segments()) == 1:
            return round(line.size * 2) / 2, True
    return None


# --- the parser ----------------------------------------------------------------------------

class PdfStructure:
    def parse(self, data: bytes, name: str, prefix: str = "", depth: int = 0) -> StructureResult:
        layout = read_layout(data)
        assets: Dict[str, bytes] = {}
        warnings: List[str] = []
        page_count = len(layout.pages)

        all_lines = {p.number: make_lines(p.words, p.number) for p in layout.pages}
        repeated, furniture = self._repeated_lines(layout.pages, all_lines)
        with_text = {n for n, lines in all_lines.items() if any(id(l) not in furniture for l in lines)}
        image_blocks, repeated_images, scanned = self._images(layout, prefix, assets, warnings, with_text)

        blocks: List[Block] = []
        for page in layout.pages:
            words = [w for line in all_lines[page.number] if id(line) not in furniture for w in line.words]
            blocks.extend(self._page_blocks(page, words))
        blocks.extend(image_blocks)
        blocks.sort(key=lambda b: (b.page, b.top, b.x0))
        blocks = self._join_tables(blocks)
        body = body_size([l for lines in all_lines.values() for l in lines if id(l) not in furniture])
        blocks = self._headings(blocks, body)

        sections, outline_used = self._sections(blocks, layout.outline, page_count)
        attachments = self._attachments(layout, prefix, assets, warnings, depth)
        for number in scanned:
            warnings.append(f"page {number}: no text layer (a scan or a picture); its text is only in the picture")

        pages = []
        for page in layout.pages:
            pages.append({"number": page.number, "width": page.width, "height": page.height,
                          "words": len(page.words), "images": len(page.images),
                          "text_layer": page.number in with_text, "scanned": page.number in scanned})
        document = {
            "schema": SCHEMA,
            "parser": PARSER,
            "file": name,
            "kind": "pdf",
            "sha256": hashlib.sha256(data).hexdigest(),
            "size_bytes": len(data),
            "page_count": page_count,
            "text_layer": bool(with_text),
            "scanned_pages": sorted(scanned),
            "metadata": layout.info,
            "outline": [{"title": b.title, "level": b.level, "page": b.page} for b in layout.outline],
            "sections_from": outline_used,
            "pages": pages,
            "repeated_lines": repeated,
            "repeated_images": repeated_images,
            "sections": sections,
            "attachments": attachments,
            "warnings": warnings,
        }
        return StructureResult(document=document, assets=assets)

    # --- repeated lines (running headers and footers) -------------------------------------

    @staticmethod
    def _repeated_lines(pages: List[PageLayout], lines: Dict[int, List[Line]]):
        if len(pages) < 3:
            return [], set()
        heights = {p.number: p.height for p in pages}
        candidates: Dict[Tuple[str, int], List[Line]] = {}
        for number, page_lines in lines.items():
            for i, line in enumerate(page_lines):
                height = heights[number]
                if line.top <= 0.07 * height:
                    below = page_lines[i + 1] if i + 1 < len(page_lines) else None
                    if below is not None and below.top - line.bottom < 1.5 * line.size:
                        continue                # text right below it: part of the content
                    zone = "top"
                elif line.bottom >= 0.93 * height:
                    above = page_lines[i - 1] if i else None
                    if above is not None and line.top - above.bottom < 1.5 * line.size:
                        continue
                    zone = "bottom"
                else:
                    continue
                key = (re.sub(r"\d+", "#", _plain(line.text)), round(line.top / 4), zone)
                candidates.setdefault(key, []).append(line)
        repeated, furniture = [], set()
        for (_, _, zone), found in candidates.items():
            pages_seen = sorted({l.page for l in found})
            if len(pages_seen) >= 3 and len(pages_seen) * 2 >= len(pages):
                furniture.update(id(l) for l in found)
                texts = sorted({l.text for l in found})
                repeated.append({"text": found[0].text if len(texts) == 1 else texts[0],
                                 "variants": len(texts), "position": zone, "pages": pages_seen})
        repeated.sort(key=lambda r: (r["position"] != "top", r["pages"][0], r["text"]))
        return repeated, furniture

    # --- one page: tables, then lines ------------------------------------------------------

    def _page_blocks(self, page: PageLayout, words: List[Word]) -> List[Block]:
        blocks: List[Block] = []
        left = list(words)
        for grid in find_grids(page.rules):
            inside = [w for w in left if grid.contains(w)]
            table = grid_table(grid, inside)
            if table:
                blocks.append(Block("table", page.number, grid.ys[0], grid.xs[0], table, pages=[page.number]))
                ids = {id(w) for w in inside}
                left = [w for w in left if id(w) not in ids]
        lines = make_lines(left, page.number)
        used = set()
        for first, last, table in find_aligned_tables(lines):
            blocks.append(Block("table", page.number, lines[first].top, lines[first].x0, table, pages=[page.number]))
            used.update(range(first, last + 1))
        free = [line for i, line in enumerate(lines) if i not in used]
        blocks.extend(Block("line", page.number, l.top, l.x0, {"line": l}) for l in free)
        return blocks

    # --- tables that run over pages (C) ----------------------------------------------------

    @staticmethod
    def _join_tables(blocks: List[Block]) -> List[Block]:
        out: List[Block] = []
        tail: Dict[int, Block] = {}                    # joined table -> its part on the latest page
        for block in blocks:
            previous = out[-1] if out else None
            if (block.kind == "table" and previous is not None and previous.kind == "table"
                    and block.page == previous.pages[-1] + 1 and _same_columns(previous.data, block.data)
                    and _first_on_page(block, blocks) and _last_on_page(tail.get(id(previous), previous), blocks)):
                rows, bold = block.data["rows"], block.data.get("bold_rows", [])
                if rows and rows[0] == previous.data["rows"][0]:
                    rows, bold = rows[1:], bold[1:]    # the header row, repeated on the new page
                previous.data["rows"].extend(rows)
                previous.data.setdefault("bold_rows", []).extend(bold)
                previous.pages.append(block.page)
                tail[id(previous)] = block
                continue
            out.append(block)
        return out

    # --- headings and paragraphs -----------------------------------------------------------

    @staticmethod
    def _headings(blocks: List[Block], body: float) -> List[Block]:
        styled: List[Tuple[Block, Optional[Tuple[float, bool]]]] = []
        for block in blocks:
            style = heading_style(block.data["line"], body) if block.kind == "line" else None
            styled.append((block, style))
        # three or more bold lines in a row are a bold paragraph, not headings
        for i, (block, style) in enumerate(styled):
            if style and style[0] < body * 1.15:
                run = [i]
                j = i + 1
                while j < len(styled) and styled[j][1] == style and styled[j][0].page == block.page:
                    run.append(j)
                    j += 1
                k = i - 1
                while k >= 0 and styled[k][1] == style and styled[k][0].page == block.page:
                    run.append(k)
                    k -= 1
                if len(run) >= 3:
                    for index in run:
                        styled[index] = (styled[index][0], None)
        levels = sorted({s for _, s in styled if s}, key=lambda s: (-s[0], not s[1]))
        rank = {style: i + 1 for i, style in enumerate(levels)}

        out: List[Block] = []
        paragraph: List[Line] = []

        def flush() -> None:
            if paragraph:
                lines = list(paragraph)
                out.append(Block("paragraph", lines[0].page, lines[0].top, min(l.x0 for l in lines), {
                    "text": "\n".join(l.text for l in lines),
                    "bbox": bbox(min(l.x0 for l in lines), lines[0].top, max(l.x1 for l in lines), lines[-1].bottom)}))
                paragraph.clear()

        for block, style in styled:
            if block.kind != "line":
                flush()
                out.append(block)
                continue
            line: Line = block.data["line"]
            if style:
                flush()
                last = out[-1] if out else None
                if (last is not None and last.kind == "heading" and last.data["style"] == style
                        and last.page == line.page and line.top - last.data["bottom"] < 0.8 * line.size):
                    last.title += " " + line.text         # a heading over two lines
                    last.data["bottom"] = line.bottom
                    last.data["bbox"][2] = r1(max(last.data["bbox"][2], line.x1))
                    last.data["bbox"][3] = r1(line.bottom)
                    continue
                out.append(Block("heading", line.page, line.top, line.x0,
                                 {"style": style, "bottom": line.bottom,
                                  "bbox": bbox(line.x0, line.top, line.x1, line.bottom)},
                                 level=rank[style], title=line.text))
                continue
            if paragraph:
                previous = paragraph[-1]
                if (line.page != previous.page or line.top - previous.bottom > 0.8 * max(line.size, previous.size)
                        or abs(line.size - previous.size) > 1):
                    flush()
            paragraph.append(line)
        flush()
        return out

    # --- sections --------------------------------------------------------------------------

    def _sections(self, blocks: List[Block], outline: List[Bookmark], page_count: int):
        marks = [b for b in outline if b.page is not None and b.title]
        if marks:
            return self._sections_from_bookmarks(blocks, marks), "bookmarks"
        if any(b.kind == "heading" for b in blocks):
            return self._sections_from_headings(blocks), "headings"
        return self._sections_by_page(blocks, page_count), "pages"

    def _sections_from_bookmarks(self, blocks: List[Block], marks: List[Bookmark]) -> dict:
        starts: List[Tuple[int, float, Bookmark]] = []
        matched = set()
        for mark in marks:
            top = mark.top if mark.top is not None else 0.0
            for block in blocks:            # the heading line that the bookmark points to
                text = block.title if block.kind == "heading" else block.data.get("text", "")
                if (block.kind in ("heading", "paragraph") and block.page == mark.page
                        and id(block) not in matched and _plain(text) == _plain(mark.title)
                        and block.top >= top - 25):
                    matched.add(id(block))
                    top = block.top
                    break
            starts.append((mark.page, top, mark))
        order = sorted(range(len(starts)), key=lambda i: (starts[i][0], starts[i][1], i))
        content = [b for b in blocks if id(b) not in matched]
        heads = [(starts[i][0], starts[i][1], starts[i][2].title, starts[i][2].level, "bookmark") for i in order]
        return self._build(content, heads)

    def _sections_from_headings(self, blocks: List[Block]) -> dict:
        heads = [(b.page, b.top, b.title, b.level, "heading") for b in blocks if b.kind == "heading"]
        content = [b for b in blocks if b.kind != "heading"]
        return self._build(content, heads)

    def _sections_by_page(self, blocks: List[Block], page_count: int) -> dict:
        heads = [(n, 0.0, f"Page {n}", 1, "page") for n in range(1, page_count + 1)]
        return self._build(blocks, heads, keys=[f"page_{n}" for n in range(1, page_count + 1)])

    def _build(self, content: List[Block], heads, keys: Optional[List[str]] = None) -> dict:
        groups: List[List[Block]] = [[] for _ in heads]
        front: List[Block] = []
        for block in content:
            position = (block.page, block.top + 0.5)
            index = -1
            for i, (page, top, *_rest) in enumerate(heads):
                if (page, top) <= position:
                    index = i
            (groups[index] if index >= 0 else front).append(block)
        sections: Dict[str, dict] = {}
        used: Dict[str, int] = {}
        counters: Dict[int, int] = {}
        if front:
            sections["front_matter"] = self._section("(before the first heading)", 0, None, "start",
                                                     front[0].page, front, counters)
            used["front_matter"] = 1
        stack: List[Tuple[int, str]] = []
        for i, (page, top, title, level, source) in enumerate(heads):
            key = keys[i] if keys else _unique(slug(title), used)
            while stack and stack[-1][0] >= level:
                stack.pop()
            parent = stack[-1][1] if stack else None
            sections[key] = self._section(title, level, parent, source, page, groups[i], counters)
            stack.append((level, key))
        return sections

    @staticmethod
    def _section(title: str, level: int, parent: Optional[str], source: str, page: int,
                 blocks: List[Block], counters: Dict[int, int]) -> dict:
        out_blocks = []
        pages = {page}
        for block in blocks:
            counters[block.page] = counters.get(block.page, 0) + 1
            item = {"id": f"p{block.page}.b{counters[block.page]}", "type": block.kind, "page": block.page}
            if block.kind == "heading":
                item.update({"text": block.title, "level": block.level, "bbox": block.data["bbox"]})
            elif block.kind == "paragraph":
                item.update({"text": block.data["text"], "bbox": block.data["bbox"]})
            elif block.kind == "table":
                rows = block.data["rows"]
                header = rows[0] if has_header(block.data) else None
                item.update({"pages": block.pages, "bbox": block.data["bbox"], "detected_by": block.data["detected_by"],
                             "columns": block.data["columns"], "header": header,
                             "rows": rows[1:] if header else rows, "column_edges": block.data["column_edges"]})
            else:
                item.update(block.data)
            pages.update(block.pages or [block.page])
            out_blocks.append(item)
        return {"title": title, "level": level, "parent": parent, "source": source,
                "pages": [min(pages), max(pages)], "blocks": out_blocks}

    # --- pictures -------------------------------------------------------------------------

    @staticmethod
    def _images(layout: DocumentLayout, prefix: str, assets: Dict[str, bytes], warnings: List[str], with_text: set):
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
                path = f"{prefix}images/p{page}_{index}.{picture.extension}"
                assets[path] = picture.data
                info = {"file": path, "format": picture.extension, "width_px": picture.width,
                        "height_px": picture.height}
            if ref is not None:
                saved[ref] = info
            return info

        blocks: List[Block] = []
        repeated: List[dict] = []
        scanned = set()
        for ref in sorted(repeated_refs):
            first = min(on_pages[ref])
            info = save(ref, first, 0) or {"file": None}
            repeated.append({**info, "pages": sorted(on_pages[ref])})
        for page in layout.pages:
            area = page.width * page.height
            big = [u for u in page.images if u.area >= 0.5 * area]
            if page.number not in with_text and big:
                scanned.add(page.number)
            index = 0
            for use in sorted(page.images, key=lambda u: (u.top, u.x0)):
                if use.ref in repeated_refs or use.area < 400:          # logos on every page, icons
                    continue
                index += 1
                info = save(use.ref, page.number, index)
                if info is None:
                    warnings.append(f"page {page.number}: a picture could not be saved (format not supported)")
                    info = {"file": None}
                data = {**info, "bbox": bbox(use.x0, use.top, use.x1, use.bottom),
                        "scan": page.number in scanned and use in big}
                blocks.append(Block("image", page.number, use.top, use.x0, data))
        return blocks, repeated, scanned

    # --- files inside the PDF ---------------------------------------------------------------

    def _attachments(self, layout: DocumentLayout, prefix: str, assets: Dict[str, bytes],
                     warnings: List[str], depth: int) -> List[dict]:
        out = []
        for index, item in enumerate(layout.attachments, start=1):
            safe = re.sub(r"[^A-Za-z0-9._-]+", "_", item.name).strip("._") or "attachment"
            path = f"{prefix}attachments/{index}_{safe}"
            assets[path] = item.data
            kind = PurePosixPath(item.name).suffix.lower().lstrip(".") or "unknown"
            entry = {"name": item.name, "kind": kind, "file": path, "size_bytes": len(item.data),
                     "sha256": hashlib.sha256(item.data).hexdigest(), "page": item.page,
                     "description": item.description, "status": "not_parsed", "document": None}
            if kind == "pdf" and depth < MAX_DEPTH:
                try:
                    inner = self.parse(item.data, item.name, prefix=f"{path}.parts/", depth=depth + 1)
                    entry["status"], entry["document"] = "parsed", inner.document
                    assets.update(inner.assets)
                except Exception as exc:  # a broken attachment must not stop the rest
                    entry["status"] = "failed"
                    warnings.append(f"attachment {item.name}: could not be read ({exc})")
            elif kind != "pdf":
                entry["status"] = "not_parsed"
                entry["note"] = "only PDF files are parsed in this version"
            out.append(entry)
        return out


# --- helpers ------------------------------------------------------------------------------

def has_header(table: dict) -> bool:
    """The first row is a header: in bold when the rows below are not, or (no bold at all)
    words only, every cell filled, while the rows below hold numbers or dates."""
    rows, bold = table["rows"], table.get("bold_rows") or []
    if len(rows) < 2:
        return False
    if bold and bold[0] and not all(bold[1:]):
        return True
    if any(bold):
        return False
    first = rows[0]
    return all(first) and not any(re.search(r"\d", cell) for cell in first) and any(
        re.search(r"\d", cell) for row in rows[1:] for cell in row)


def _same_columns(a: dict, b: dict) -> bool:
    if a["columns"] != b["columns"]:
        return False
    if a["rows"] and b["rows"] and a["rows"][0] == b["rows"][0]:
        return True
    edges_a, edges_b = a["column_edges"], b["column_edges"]
    return all(abs(x - y) <= 4 for x, y in zip(edges_a[:-1], edges_b[:-1]))


def _first_on_page(block: Block, blocks: List[Block]) -> bool:
    return next((b for b in blocks if b.page == block.page), None) is block


def _last_on_page(block: Block, blocks: List[Block]) -> bool:
    return [b for b in blocks if b.page == block.page][-1] is block


def slug(title: str) -> str:
    plain = unicodedata.normalize("NFKD", title)
    plain = "".join(c for c in plain if not unicodedata.combining(c)).lower()
    plain = re.sub(r"[^a-z0-9]+", "_", plain).strip("_")
    return plain[:60].rstrip("_") or "section"


def _unique(key: str, used: Dict[str, int]) -> str:
    if key not in used:
        used[key] = 1
        return key
    used[key] += 1
    candidate = f"{key}_{used[key]}"
    while candidate in used:
        used[key] += 1
        candidate = f"{key}_{used[key]}"
    used[candidate] = 1
    return candidate
