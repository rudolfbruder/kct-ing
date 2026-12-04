"""Helpers shared by the tests: the fake-AI base class, case data, small PDFs, hidden packages.

    class MyTest(FakeAiTest):              fake AI, temporary storage, clean KCT_* settings
        def test_x(self):
            bench = self.services()        the bench domain on a temporary SQLite database
"""
from __future__ import annotations

import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from app.Domain.Evidence.Services.evidence_service import EvidenceService
from app.Domain.Storage.Drivers.memory_bench_repository import MemoryBenchRepository
from app.Domain.Storage.Drivers.sqlite_bench_repository import SqliteBenchRepository
from app.Providers import bench_service_provider
from app.Support.config import settings

ROOT = Path(__file__).resolve().parent.parent          # the project folder

# Packages the ING machine does not have; hidden() makes "import <package>" fail.
PACKAGES = ("docx", "pypdf", "PIL", "reportlab")


def hidden() -> dict:
    """sys.modules entries that make "import <package>" fail, submodules already loaded included."""
    return {name: None for name in list(sys.modules) + list(PACKAGES)
            if name.split(".")[0] in PACKAGES}


def case_data(reference: str = "KC-1", **changes) -> dict:
    data = {"reference": reference, "title": "Sample", "steps": [
        {"ref": "01", "description": "Check A", "desired_result": "pass"},
        {"ref": "02", "description": "Check B", "desired_result": "fail", "desired_reason": "B is missing",
         "desired_evidence": [{"file": "EV-01 tickets.docx", "location": "page 1"}]},
    ]}
    data.update(changes)
    return data


def pdf(pages) -> bytes:
    """A small PDF with one line of text per page (needs reportlab)."""
    from reportlab.pdfgen import canvas

    buffer = io.BytesIO()
    page = canvas.Canvas(buffer)
    for text in pages:
        page.drawString(72, 720, text)
        page.showPage()
    page.save()
    return buffer.getvalue()


class FakeAiTest(unittest.TestCase):
    """Runs with the fake AI and a temporary storage folder, whatever the developer's settings."""

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="kct-bench-"))
        env = {k: v for k, v in os.environ.items() if not k.startswith("KCT_")}
        # NO_GCE_CHECK: google.auth does not wait for a Workbench metadata server that is not there.
        env.update(NO_GCE_CHECK="True", KCT_ENV_FILE="", KCT_AI_PROVIDER="fake", KCT_STORAGE_ROOT=str(self.tmp))
        patcher = mock.patch.dict(os.environ, env, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        # settings() is cached: read this test's environment, and give the next test its own again.
        settings.cache_clear()
        self.addCleanup(settings.cache_clear)

    def services(self, driver: str = "sqlite"):
        """The bench domain (kct.bench) on a temporary database ("sqlite" or "memory")."""
        database = SqliteBenchRepository(self.tmp / "bench.sqlite") if driver == "sqlite" else MemoryBenchRepository()
        return bench_service_provider.register(database, EvidenceService(self.tmp / "evidences"))
