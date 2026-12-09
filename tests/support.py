"""Helpers shared by the tests.

    domain = evidence_domain(tmp)        the evidence domain on a temporary folder, results in memory
    with clean_settings(tmp): ...        KCT_* settings of the test only, never the developer's .env
"""
from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

from app.Domain.Evidence.Services.local_evidence_storage import LocalEvidenceStorage
from app.Domain.Evidence.Services.memory_parse_result_repository import MemoryParseResultRepository
from app.Providers import evidence_service_provider
from app.Support.config import settings

ROOT = Path(__file__).resolve().parent.parent          # the project folder


def evidence_domain(folder: Path):
    return evidence_service_provider.register(settings(), storage=LocalEvidenceStorage(folder),
                                              results=MemoryParseResultRepository())


@contextmanager
def clean_settings(storage: Path, **values: str):
    env = {k: v for k, v in os.environ.items() if not k.startswith("KCT_")}
    env.update(KCT_ENV_FILE="", KCT_STORAGE_ROOT=str(storage), **values)
    with mock.patch.dict(os.environ, env, clear=True):
        settings.cache_clear()
        try:
            yield
        finally:
            settings.cache_clear()
