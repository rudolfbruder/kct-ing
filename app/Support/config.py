"""Application settings, read once from the environment and .env (Laravel: config/*.php)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]          # the project folder (app/Support/config.py)


@dataclass(frozen=True)
class Settings:
    storage_root: Path            # logs, and the evidence folder when evidence_driver is "local"
    # Where evidence PDFs are read from and the JSON is written to: "local" or "gcs".
    evidence_driver: str
    local_evidence_root: Path     # evidence_driver "local": a folder
    bucket: str                   # evidence_driver "gcs": the bucket name (without gs://)
    # Where every parse result is recorded: "memory" (nothing kept) or "bigquery".
    results_driver: str
    gcp_project: str              # empty: the project of the Google login
    bq_dataset: str
    bq_table: str
    bq_location: str
    # The parsing agent (agents/kct_parsing): which Gemini model, and the Vertex AI region.
    agent_model: str
    vertex_location: str
    # Files inside evidence: how many levels deep they are parsed, and the biggest file parsed.
    max_attachment_depth: int     # 2: attachments, and the files and pictures inside them
    max_attachment_bytes: int

    @property
    def logs_dir(self) -> Path:
        return self.storage_root / "logs"

    @property
    def downloads_dir(self) -> Path:
        return self.storage_root / "downloads"


def load_env_file(path: Path | None = None) -> None:
    """Read KEY=VALUE lines from .env into the environment (no python-dotenv needed).

    Variables already set win, so a notebook cell or the shell can override .env.
    KCT_ENV_FILE picks another file; empty disables it.
    """
    if path is None:
        path = Path(os.environ.get("KCT_ENV_FILE", str(BASE / ".env")))
    if not path.is_file():          # also when KCT_ENV_FILE is empty: Path("") is the folder "."
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip().removeprefix("export ")
        if line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip().strip('"').strip("'")
        if not value:
            continue
        os.environ.setdefault(key.strip(), value)


@lru_cache(maxsize=1)
def settings() -> Settings:
    load_env_file()
    env = os.environ.get
    storage_root = Path(env("KCT_STORAGE_ROOT", BASE / "storage"))
    return Settings(
        storage_root=storage_root,
        evidence_driver=env("KCT_EVIDENCE_DRIVER", "local").lower(),
        local_evidence_root=Path(env("KCT_LOCAL_EVIDENCE_ROOT", storage_root / "evidence")),
        bucket=env("KCT_BUCKET", "").removeprefix("gs://").strip("/"),
        results_driver=env("KCT_RESULTS_DRIVER", "memory").lower(),
        gcp_project=env("KCT_PROJECT_ID", ""),
        bq_dataset=env("KCT_BQ_DATASET", ""),
        bq_table=env("KCT_BQ_TABLE", "evidences"),
        bq_location=env("KCT_BQ_LOCATION", "EU"),
        agent_model=env("KCT_AGENT_MODEL", "gemini-2.5-flash"),
        vertex_location=env("KCT_VERTEX_LOCATION", "europe-west4"),
        max_attachment_depth=int(env("KCT_MAX_ATTACHMENT_DEPTH", "2")),
        max_attachment_bytes=int(env("KCT_MAX_ATTACHMENT_BYTES", str(200 * 1024 * 1024))),
    )
