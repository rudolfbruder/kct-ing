"""One place that builds every service, for the API and for notebooks alike."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from bootstrap.logging import configure_logging
from app.Domain.Ai.Actions.ask_ai import AskService
from app.Domain.Bench.Services.case_service import CaseService
from app.Domain.Bench.Services.run_service import RunService
from app.Support.config import settings
from app.Domain.Storage.Services import database_manager
from app.Domain.Evidence.Services.docx_converter import DocxConverter
from app.Domain.Evidence.Services.evidence_service import EvidenceService
from app.Domain.Evidence.Services.evidence_splitter import EvidenceSplitter
from app.Domain.Evidence.Services.excel_converter import ExcelConverter
from app.Domain.Evidence.Services.msg_converter import MsgConverter
from app.Domain.Evidence.Services.evidence_structure_service import EvidenceStructureService


@dataclass(frozen=True)
class App:
    ask: AskService
    docx_converter: DocxConverter
    excel_converter: ExcelConverter
    msg_converter: MsgConverter
    bench_cases: CaseService
    bench_runs: RunService
    structures: EvidenceStructureService


@lru_cache(maxsize=1)
def boot() -> App:
    configure_logging(settings())
    docx_converter = DocxConverter(settings().docx_engine)
    excel_converter = ExcelConverter()
    msg_converter = MsgConverter(docx_converter, excel_converter)
    bench_cases = CaseService(database_manager.bench_repository(),
                              EvidenceService(settings().bench_evidences_root, docx_converter, excel_converter,
                                              msg_converter, EvidenceSplitter.from_settings(settings())))
    return App(
        ask=AskService(),
        docx_converter=docx_converter,
        excel_converter=excel_converter,
        msg_converter=msg_converter,
        bench_cases=bench_cases,
        bench_runs=RunService(bench_cases.database, bench_cases),
        structures=EvidenceStructureService(settings().storage_root / "structure"),
    )
