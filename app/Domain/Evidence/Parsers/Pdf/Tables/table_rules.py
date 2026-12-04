"""Rules shared by both kinds of tables: is the first row a header, are two tables the same columns."""
from __future__ import annotations

import re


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


def same_columns(a: dict, b: dict) -> bool:
    if a["columns"] != b["columns"]:
        return False
    if a["rows"] and b["rows"] and a["rows"][0] == b["rows"][0]:
        return True
    edges_a, edges_b = a["column_edges"], b["column_edges"]
    return all(abs(x - y) <= 4 for x, y in zip(edges_a[:-1], edges_b[:-1]))
