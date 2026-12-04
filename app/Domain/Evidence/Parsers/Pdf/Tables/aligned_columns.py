"""Tables without borders: lines of text with the same empty gaps between columns (system exports).

A line with nothing in the first column, or text in one column only, continues the row above
(a wrapped cell).
"""
from __future__ import annotations

from typing import List, Optional, Tuple

from app.Domain.Evidence.Parsers.Pdf.pdf_layout import Word, r1
from app.Domain.Evidence.Parsers.Pdf.pdf_parse_context import Line, bbox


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
