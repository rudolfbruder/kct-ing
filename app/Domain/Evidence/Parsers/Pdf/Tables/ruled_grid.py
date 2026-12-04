"""Tables with drawn borders: horizontal and vertical lines that cross form a grid."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from app.Domain.Evidence.Parsers.Pdf.pdf_layout import Rule, Word, r1
from app.Domain.Evidence.Parsers.Pdf.pdf_parse_context import bbox, make_lines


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
