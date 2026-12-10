"""DownloadEvidence: copy a PDF and its parse output from the storage to a folder on this machine.

    folder = kct.evidence.download_evidence.execute("IAM/KC-0472/EV-07.pdf")
    # <storage>/downloads/IAM/KC-0472/EV-07.pdf
    # <storage>/downloads/IAM/KC-0472/EV-07.structure/structure.json, images/..., attachments/...

On Vertex AI Workbench the files then show in JupyterLab's file browser: right-click, Download.
The bucket's own access rules still apply: the copy is made with the machine's Google login.
"""
from __future__ import annotations

from pathlib import Path
from typing import List

from app.Domain.Evidence.Actions.parse_evidence import output_folder
from app.Domain.Evidence.Contracts.evidence_storage import EvidenceStorage
from app.Domain.Evidence.Services.local_evidence_storage import LocalEvidenceStorage


class DownloadEvidence:
    def __init__(self, storage: EvidenceStorage, downloads: Path) -> None:
        self.storage = storage
        self.downloads = LocalEvidenceStorage(downloads)   # keeps every path inside the folder

    def execute(self, path: str) -> List[Path]:
        """The paths of the copied files on this machine: the PDF first, then its output."""
        files = [path] + self.storage.list(output_folder(path))
        for file in files:
            self.downloads.write(file, self.storage.read(file))
        return [Path(self.downloads.uri(file)) for file in files]
