"""StructureApp: parse the evidence of a case from Jupyter and look at the JSON.

    from app.Presentation.structure_viewer import StructureApp
    StructureApp(kct.evidence)

Type the case's folder, list its PDFs, pick some, parse them. The JSON of the last file is
shown with Jupyter's own JSON viewer, a tree you can open and close.
"""
from __future__ import annotations

from html import escape
from typing import List

from app.Domain.Evidence.Data.parse_result import ParseResultData
from app.Domain.Evidence.Data.structured_document import StructuredDocumentData
from app.Providers.evidence_service_provider import EvidenceDomain

ERROR = "<span style='color:#991B1B'>{}</span>"


def summary(document: StructuredDocumentData) -> str:
    """One line about the document, for example "EV-07.pdf: 4 pages, 6 sections (from bookmarks), 2 tables"."""
    tables = len(document.blocks("table"))
    pictures = len(document.blocks("image"))
    return (f"{document.file}: {document.page_count} pages, {len(document.sections)} sections "
            f"(from {document.sections_from}), {tables} tables, {pictures} pictures, "
            f"{len(document.attachments)} attachments, {len(document.warnings)} warnings")


class StructureApp:
    """The buttons only call list_files() and parse_selected(), so tests can use those directly."""

    def __init__(self, evidence: EvidenceDomain, show: bool = True) -> None:
        import ipywidgets as w

        self.evidence = evidence
        self.prefix = w.Text(description="Folder", placeholder="KC-0472/")
        self.case_id = w.Text(description="Case id", placeholder="KC-0472")
        self.picker = w.SelectMultiple(options=[], description="Files", rows=8, layout=w.Layout(width="560px"))
        self.status = w.HTML("")
        self.summary = w.HTML("")
        self.output = w.Output()

        list_button = w.Button(description="List files")
        list_button.on_click(lambda _: self.list_files())
        parse_button = w.Button(description="Parse selected", button_style="warning")
        parse_button.on_click(lambda _: self.parse_selected())

        self.widget = w.VBox([w.HBox([self.prefix, list_button]), self.picker, w.HBox([self.case_id, parse_button]),
                              self.status, self.summary, self.output])
        if show:
            from IPython.display import display

            display(self.widget)

    def list_files(self) -> List[str]:
        prefix = self.prefix.value.strip()
        try:
            files = self.evidence.queries.files(prefix)
        except Exception as exc:    # a wrong bucket or login is shown in the app, it does not break the notebook
            self.status.value = ERROR.format(escape(f"Could not list the files: {exc}"))
            return []

        self.picker.options = files
        self.status.value = f"{len(files)} PDF files"
        # The case's folder is usually named after the case, so it is a good first guess.
        if not self.case_id.value and prefix.strip("/"):
            self.case_id.value = prefix.strip("/").split("/")[0]
        return files

    def parse_selected(self) -> List[ParseResultData]:
        case_id = self.case_id.value.strip()
        if not case_id or not self.picker.value:
            self.status.value = "<b>Pick files and give the case id first.</b>"
            return []

        results, lines = [], []
        for path in self.picker.value:
            try:
                result = self.evidence.parse_evidence.execute(case_id, path)
            except Exception as exc:    # one bad file does not stop the others
                lines.append(ERROR.format(escape(f"✘ {path}: {exc}")))
                continue
            results.append(result)
            lines.append(f"✔ {escape(path)} saved to <code>{escape(result.output_uri)}</code>")
        self.status.value = "<br>".join(lines)

        if results:
            self.show(results[-1])
        return results

    def show(self, result: ParseResultData) -> None:
        from IPython.display import JSON, display

        self.summary.value = f"<b>{escape(summary(result.document))}</b>"
        self.output.clear_output()
        with self.output:
            display(JSON(result.document.to_json(), root=result.document.file))
