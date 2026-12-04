"""See the structured JSON of an evidence file in Jupyter: a JSON tree you can open and close.

    from app.Presentation.structure_viewer import StructureApp, show_structure
    StructureApp(kct.evidence, folder)         pick a PDF (or upload one), Parse, see the JSON
    show_structure(json_path)                  the tree of one structure.json, without the app

The tree is the JSON itself (keys and values exactly as in the file), with three helps:
- each section and block shows a one-line summary, so a closed item still says what it is;
- a table block also shows its rows as a grid;
- a picture block shows the picture.
"Raw JSON" shows the file as text. Pure HTML: works in Jupyter, VS Code and exported notebooks.
"""
from __future__ import annotations

import base64
import json
from html import escape
from pathlib import Path
from typing import List, Optional

from app.Domain.Evidence.Data.uploaded_file import UploadedFile
from app.Providers.evidence_service_provider import EvidenceDomain

ORANGE, NAVY = "#FF6200", "#000066"
MIME = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg"}
MAX_PICTURE = 3 * 1024 * 1024

STYLE = """
<style>
.kct-tree { font-family: ui-monospace, Menlo, Consolas, monospace; font-size: 12.5px; color: #111827; line-height: 1.5; }
.kct-tree details { margin-left: 14px; }
.kct-tree > details { margin-left: 0; }
.kct-tree summary { cursor: pointer; list-style: none; }
.kct-tree summary::-webkit-details-marker { display: none; }
.kct-tree summary::before { content: "▸"; color: #9CA3AF; display: inline-block; width: 12px; }
.kct-tree details[open] > summary::before { content: "▾"; }
.kct-tree .row { margin-left: 26px; white-space: pre-wrap; }
.kct-tree .k { color: """ + NAVY + """; font-weight: 600; }
.kct-tree .s { color: #065F46; }
.kct-tree .n { color: #9A3412; }
.kct-tree .z { color: #6B7280; font-style: italic; }
.kct-tree .hint { color: #6B7280; font-family: -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif; }
.kct-tree .tag { border-radius: 6px; padding: 0 6px; margin-right: 4px; font-size: 11px; font-weight: 700;
  font-family: -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif; }
.kct-tree .t-table { background: #DBEAFE; color: #1E3A8A; } .kct-tree .t-paragraph { background: #F3F4F6; color: #374151; }
.kct-tree .t-image { background: #FCE7F3; color: #9D174D; } .kct-tree .t-heading { background: #FEF3C7; color: #92400E; }
.kct-tree .t-section { background: #FFEDD5; color: #9A3412; }
.kct-tree .t-list { background: #DCFCE7; color: #166534; } .kct-tree .t-link { background: #E0E7FF; color: #3730A3; }
.kct-tree .t-field { background: #F3E8FF; color: #6B21A8; }
.kct-tree table.grid { border-collapse: collapse; margin: 4px 0 6px 26px; font-size: 12px;
  font-family: -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif; }
.kct-tree table.grid td, .kct-tree table.grid th { border: 1px solid #D1D5DB; padding: 2px 8px; vertical-align: top; text-align: left; }
.kct-tree table.grid th { background: #F9FAFB; }
.kct-tree .items { margin: 4px 0 6px 40px; font-family: -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif; }
.kct-tree img { margin: 4px 0 6px 26px; max-width: 320px; border: 1px solid #E5E7EB; }
.kct-sum { font-family: -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif; border: 1px solid #E5E7EB;
  border-radius: 12px; padding: 12px 16px; margin-bottom: 10px; }
.kct-sum .title { font-size: 16px; font-weight: 700; color: """ + NAVY + """; }
.kct-sum .chips { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
.kct-sum .chip { background: #F3F4F6; border-radius: 999px; padding: 2px 10px; font-size: 12px; }
.kct-sum .warn { background: #FFF7ED; border: 1px solid #FED7AA; color: #9A3412; border-radius: 8px;
  padding: 6px 10px; font-size: 12px; margin-top: 8px; }
.kct-raw { font-family: ui-monospace, Menlo, Consolas, monospace; font-size: 12px; white-space: pre; max-height: 600px;
  overflow: auto; background: #F9FAFB; border: 1px solid #E5E7EB; border-radius: 8px; padding: 10px; }
</style>
"""


def _scalar(value) -> str:
    if value is None:
        return "<span class='z'>null</span>"
    if isinstance(value, bool):
        return f"<span class='n'>{'true' if value else 'false'}</span>"
    if isinstance(value, (int, float)):
        return f"<span class='n'>{value}</span>"
    return f"<span class='s'>{escape(json.dumps(value, ensure_ascii=False))}</span>"


def _short(text: str, size: int = 80) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= size else text[:size - 1] + "…"


def _hint(value) -> str:
    """The one-line summary next to a closed object."""
    if isinstance(value, dict):
        kind = value.get("type")
        if kind == "table":
            rows = len(value.get("rows") or [])
            pages = value.get("pages") or [value.get("page")]
            where = f"pages {pages[0]}-{pages[-1]}" if len(pages) > 1 else f"page {pages[0]}"
            return (f"<span class='tag t-table'>table</span><span class='hint'>{value.get('columns')} columns × "
                    f"{rows} rows · {where} · {escape(str(value.get('detected_by', '')))}</span>")
        if kind in ("paragraph", "heading"):
            return (f"<span class='tag t-{kind}'>{kind}</span><span class='hint'>p{value.get('page')} · "
                    f"{escape(_short(value.get('text', '')))}</span>")
        if kind == "list":
            items = value.get("items") or []
            first = items[0].get("text", "") if items else ""
            return (f"<span class='tag t-list'>{'numbered list' if value.get('ordered') else 'list'}</span>"
                    f"<span class='hint'>p{value.get('page')} · {len(items)} items · {escape(_short(first, 60))}</span>")
        if kind == "image":
            note = "scan" if value.get("scan") else (value.get("file") or "not saved")
            return f"<span class='tag t-image'>image</span><span class='hint'>p{value.get('page')} · {escape(str(note))}</span>"
        if "blocks" in value and "title" in value:
            pages = value.get("pages") or ["?", "?"]
            return (f"<span class='tag t-section'>section</span><span class='hint'>{escape(_short(value['title'], 60))} · "
                    f"pages {pages[0]}-{pages[-1]} · {len(value['blocks'])} blocks</span>")
        if "uri" in value:
            return (f"<span class='tag t-link'>link</span><span class='hint'>p{value.get('page')} · "
                    f"{escape(_short(value.get('text') or '', 30))} → {escape(_short(value['uri'], 60))}</span>")
        if "name" in value and "checked" in value:
            shown = ("☑" if value.get("checked") else "☐") if value.get("checked") is not None else value.get("value")
            return (f"<span class='tag t-field'>{escape(str(value.get('type')))}</span><span class='hint'>"
                    f"{escape(str(value['name']))} = {escape(_short(str(shown), 60))}</span>")
        if "name" in value and "status" in value:
            return f"<span class='hint'>{escape(str(value['name']))} · {escape(str(value['status']))}</span>"
        return f"<span class='hint'>{{{len(value)} keys}}</span>"
    if isinstance(value, list):
        return f"<span class='hint'>[{len(value)} items]</span>"
    return ""


def _grid(block: dict) -> str:
    header = block.get("header")
    rows = block.get("rows") or []
    head = "".join(f"<th>{escape(str(c))}</th>" for c in header) if header else ""
    body = "".join("<tr>" + "".join(f"<td>{escape(str(c))}</td>" for c in row) + "</tr>" for row in rows)
    return f"<table class='grid'>{'<tr>' + head + '</tr>' if head else ''}{body}</table>"


def _picture(block: dict, base: Optional[Path]) -> str:
    file = block.get("file")
    if not file or base is None:
        return ""
    path = base / file
    mime = MIME.get(path.suffix.lower().lstrip("."))
    if not mime or not path.is_file() or path.stat().st_size > MAX_PICTURE:
        return ""
    data = base64.b64encode(path.read_bytes()).decode()
    return f"<img src='data:{mime};base64,{data}' alt='{escape(file)}'>"


def _node(key: Optional[str], value, depth: int, base: Optional[Path], open_keys: set) -> str:
    label = f"<span class='k'>{escape(json.dumps(key, ensure_ascii=False))}</span>: " if key is not None else ""
    if not isinstance(value, (dict, list)) or not value:
        empty = "{}" if isinstance(value, dict) else "[]" if isinstance(value, list) else None
        return f"<div class='row'>{label}{_scalar(value) if empty is None else empty}</div>"
    opened = depth < 1 or key in open_keys
    extra = ""
    if isinstance(value, dict) and value.get("type") == "table":
        extra = _grid(value)
    elif isinstance(value, dict) and value.get("type") == "image":
        extra = _picture(value, base)
    elif isinstance(value, dict) and value.get("type") == "list":
        tag = "ol" if value.get("ordered") else "ul"
        extra = (f"<{tag} class='items'>" + "".join(
            f"<li style='margin-left:{(i.get('level', 1) - 1) * 16}px'>{escape(str(i.get('text', '')))}</li>"
            for i in value.get("items") or []) + f"</{tag}>")
    items = value.items() if isinstance(value, dict) else ((None, v) for v in value)
    inner = "".join(_node(k, v, depth + 1, base, open_keys) for k, v in items)
    bracket = "{" if isinstance(value, dict) else "["
    return (f"<details{' open' if opened else ''}><summary>{label}{bracket} {_hint(value)}</summary>"
            f"{extra}{inner}</details>")


def tree_html(document: dict, base: Optional[Path] = None) -> str:
    """The JSON as a tree; the top level and the list of sections are open."""
    return STYLE + "<div class='kct-tree'>" + _node(None, document, 0, base, {"sections"}) + "</div>"


def summary_html(document: dict) -> str:
    sections = document.get("sections") or {}
    blocks = [b for s in sections.values() for b in s.get("blocks", [])]
    count = lambda kind: sum(1 for b in blocks if b.get("type") == kind)   # noqa: E731
    chips = [f"{document.get('page_count')} pages", f"{len(sections)} sections (from {document.get('sections_from')})",
             f"{count('table')} tables", f"{count('paragraph')} paragraphs", f"{count('image')} pictures",
             f"{count('list')} lists", f"{len(document.get('links') or [])} links",
             f"{len(document.get('form_fields') or [])} form fields",
             f"{len(document.get('attachments') or [])} attachments",
             f"text layer: {'yes' if document.get('text_layer') else 'no'}"]
    if document.get("scanned_pages"):
        chips.append(f"scanned pages: {', '.join(str(p) for p in document['scanned_pages'])}")
    warnings = "".join(f"<div class='warn'>{escape(w)}</div>" for w in document.get("warnings") or [])
    return (STYLE + f"<div class='kct-sum'><div class='title'>{escape(str(document.get('file')))}</div>"
            f"<div class='chips'>{''.join(f'<span class=chip>{escape(c)}</span>' for c in chips)}</div>{warnings}</div>")


def raw_html(document: dict) -> str:
    return STYLE + f"<div class='kct-raw'>{escape(json.dumps(document, ensure_ascii=False, indent=2))}</div>"


def show_structure(json_path: Path):
    """Display one structure.json in a notebook (summary and tree)."""
    from IPython.display import HTML, display

    json_path = Path(json_path)
    document = json.loads(json_path.read_text(encoding="utf-8"))
    display(HTML(summary_html(document) + tree_html(document, json_path.parent)))


def _uploads(value) -> List[tuple]:
    if isinstance(value, dict):  # ipywidgets 7
        return [(name, bytes(item["content"])) for name, item in value.items()]
    return [(item["name"], bytes(item["content"])) for item in value or ()]


class StructureApp:
    """Pick a PDF from a folder or upload one, click Parse, see the JSON. Needs ipywidgets."""

    def __init__(self, evidence: EvidenceDomain, folder: Optional[Path] = None, show: bool = True) -> None:
        self.evidence = evidence
        self.folder = Path(folder) if folder else None
        self.json_path: Optional[Path] = None
        self._build()
        if show:
            from IPython.display import display

            display(self.widget)

    def files(self) -> List[Path]:
        if not self.folder or not self.folder.exists():
            return []
        return sorted(p for p in self.folder.rglob("*") if p.is_file() and self.evidence.parsers.supports(p.name))

    def _build(self) -> None:
        import ipywidgets as w

        options = [(str(p.relative_to(self.folder)), str(p)) for p in self.files()]
        self.picker = w.Dropdown(options=options, description="Evidence", layout=w.Layout(width="560px"))
        self.upload = w.FileUpload(accept=".pdf", multiple=False, description="Upload PDF")
        self.button = w.Button(description="Parse", button_style="warning")
        self.button.on_click(lambda _: self.parse_selected())
        self.status = w.HTML("")
        self.summary = w.HTML("")
        self.tree = w.HTML("")
        self.raw = w.HTML("")
        self.tabs = w.Tab(children=[self.tree, self.raw])
        self.tabs.set_title(0, "JSON tree")
        self.tabs.set_title(1, "Raw JSON")
        self.widget = w.VBox([w.HBox([self.picker, self.upload, self.button]), self.status, self.summary, self.tabs])

    def parse_selected(self) -> Optional[Path]:
        uploads = _uploads(self.upload.value)
        try:
            if uploads:
                name, content = uploads[0]
                self.evidence.parse_evidence.execute(UploadedFile(name=name, data=content))
                try:
                    self.upload.value = ()            # the next Parse uses the picker again
                except Exception:
                    pass
                return self.show(self.evidence.parsed.json_path(name))
            if self.picker.value:
                path = Path(self.picker.value)
                self.evidence.parse_evidence.execute(path)
                return self.show(self.evidence.parsed.json_path(path.name))
            self.status.value = "<b>Choose or upload a PDF first.</b>"
        except Exception as exc:  # shown in the app, never a crash of the notebook
            self.status.value = f"<span style='color:#991B1B'>Could not parse: {escape(str(exc))}</span>"
        return None

    def show(self, json_path: Path) -> Path:
        self.json_path = Path(json_path)
        document = json.loads(self.json_path.read_text(encoding="utf-8"))
        self.status.value = f"Saved: <code>{escape(str(self.json_path))}</code>"
        self.summary.value = summary_html(document)
        self.tree.value = tree_html(document, self.json_path.parent)
        self.raw.value = raw_html(document)
        return self.json_path
