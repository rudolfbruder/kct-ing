"""GcsEvidenceStorage: evidence in a Google Cloud Storage bucket (google-cloud-storage).

    storage = GcsEvidenceStorage("kct-evidence", project="my-project")
    storage.list("KC-0472/")          ["KC-0472/EV-07.pdf", ...]

Logs in as the Google login of the machine (on Vertex AI Workbench: its service account).
"""
from __future__ import annotations

import mimetypes
from typing import List

from app.Domain.Evidence.Contracts.evidence_storage import EvidenceStorage
from app.Domain.Evidence.Exceptions import EvidenceNotFound, StorageConfigurationError


class GcsEvidenceStorage(EvidenceStorage):
    def __init__(self, bucket: str, project: str = "", client=None) -> None:
        if not bucket:
            raise StorageConfigurationError("KCT_BUCKET is empty: set the bucket that holds the evidence")
        self.bucket_name = bucket
        self.project = project
        self._client = client

    @property
    def client(self):
        if self._client is None:
            from google.cloud import storage

            self._client = storage.Client(project=self.project or None)
        return self._client

    def list(self, prefix: str = "") -> List[str]:
        return sorted(blob.name for blob in self.client.list_blobs(self.bucket_name, prefix=prefix)
                      if not blob.name.endswith("/"))

    def read(self, path: str) -> bytes:
        from google.api_core.exceptions import NotFound

        try:
            return self.client.bucket(self.bucket_name).blob(path).download_as_bytes()
        except NotFound as exc:
            raise EvidenceNotFound(f"{self.uri(path)} does not exist") from exc

    def write(self, path: str, data: bytes) -> None:
        content_type = mimetypes.guess_type(path)[0] or "application/octet-stream"
        self.client.bucket(self.bucket_name).blob(path).upload_from_string(data, content_type=content_type)

    def delete_folder(self, prefix: str) -> None:
        for blob in self.client.list_blobs(self.bucket_name, prefix=prefix):
            blob.delete()

    def uri(self, path: str) -> str:
        return f"gs://{self.bucket_name}/{path}"
