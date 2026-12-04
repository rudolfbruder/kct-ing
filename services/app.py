"""One place that builds every service, for the API and for notebooks alike."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from bootstrap.logging import configure_logging
from services.ai.ask_service import AskService
from services.bench.case_service import CaseService
from services.bench.run_service import RunService
from services.config import settings
from services.database import manager as database_manager
from services.evidences.docx_converter import DocxConverter
from services.evidences.evidence_service import EvidenceService
from services.evidences.evidence_splitter import EvidenceSplitter
from services.evidences.excel_converter import ExcelConverter
from services.evidences.msg_converter import MsgConverter
from services.structure.structure_service import EvidenceStructureService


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
