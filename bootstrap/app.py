"""boot(): builds the app once, for the API and the notebooks alike.

    from bootstrap.app import boot
    kct = boot()                                         reads KCT_* settings, sets up logging
    kct.evidence.queries.files("KC-0472/")               PDFs in the bucket (or folder)
    result = kct.evidence.parse_evidence.execute("KC-0472", "KC-0472/EV-07.pdf")
    kct.evidence.queries.results("KC-0472")              what was parsed for the case

Changes go through Actions (kct.evidence.parse_evidence), reading through Queries
(kct.evidence.queries). routes/api.py uses the same object.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from app.Providers import evidence_service_provider
from app.Providers.evidence_service_provider import EvidenceDomain
from app.Support.config import settings
from bootstrap.logging import configure_logging


@dataclass(frozen=True)
class App:
    evidence: EvidenceDomain


@lru_cache(maxsize=1)
def boot() -> App:
    config = settings()
    configure_logging(config)
    return App(evidence=evidence_service_provider.register(config))
