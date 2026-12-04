"""boot(): builds every domain once, for the API, the notebooks and the apps alike.

    from bootstrap.app import boot
    kct = boot()                                    reads KCT_* settings, sets up logging
    kct.ai.ask.execute("What is 5+2?")
    kct.bench.import_cases.execute("docs/samples/bench_cases_SAMPLE.json")
    kct.bench.upload_case_evidence.execute("KC-0472", [UploadedFile(name, data)])
    run = kct.bench.launch_run.execute("KC-0472")   run.result, run.score
    kct.bench.cases.list(), kct.bench.runs.list("KC-0472")
    kct.evidence.parse_evidence.execute(Path("EV-07.pdf"))

Each domain is registered by its provider in app/Providers/ (Laravel: service providers).
Changes go through Actions (kct.<domain>.<action>.execute(...)); reading goes through
Queries (kct.bench.cases, kct.bench.runs, kct.evidence.parsed). routes/api.py uses the
same object, so the API and the notebooks run the same code.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from app.Domain.Evidence.Services.evidence_service import EvidenceService
from app.Domain.Evidence.Services.evidence_splitter import EvidenceSplitter
from app.Domain.Storage.Services import database_manager
from app.Providers import ai_service_provider, bench_service_provider, evidence_service_provider
from app.Providers.ai_service_provider import AiDomain
from app.Providers.bench_service_provider import BenchDomain
from app.Providers.evidence_service_provider import EvidenceDomain
from app.Support.config import settings
from bootstrap.logging import configure_logging


@dataclass(frozen=True)
class App:
    ai: AiDomain
    evidence: EvidenceDomain
    bench: BenchDomain


@lru_cache(maxsize=1)
def boot() -> App:
    config = settings()
    configure_logging(config)
    evidence = evidence_service_provider.register(config)
    bench_evidence = EvidenceService(config.bench_evidences_root, evidence.docx_converter, evidence.excel_converter,
                                     evidence.msg_converter, EvidenceSplitter.from_settings(config))
    bench = bench_service_provider.register(database_manager.bench_repository(config), bench_evidence)
    return App(ai=ai_service_provider.register(), evidence=evidence, bench=bench)
