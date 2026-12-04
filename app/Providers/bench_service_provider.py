"""BenchServiceProvider: builds the bench domain once: its queries and actions."""
from __future__ import annotations

from dataclasses import dataclass

from app.Domain.Bench.Actions.archive_case import ArchiveCase
from app.Domain.Bench.Actions.create_case import CreateCase
from app.Domain.Bench.Actions.execute_run import ExecuteRun
from app.Domain.Bench.Actions.export_cases import ExportCases
from app.Domain.Bench.Actions.import_cases import ImportCases
from app.Domain.Bench.Actions.launch_run import LaunchRun
from app.Domain.Bench.Actions.start_run import StartRun
from app.Domain.Bench.Actions.update_case import UpdateCase
from app.Domain.Bench.Actions.upload_case_evidence import UploadCaseEvidence
from app.Domain.Bench.Queries.case_queries import CaseQueries
from app.Domain.Bench.Queries.run_queries import RunQueries
from app.Domain.Evidence.Services.evidence_service import EvidenceService
from app.Domain.Storage.Contracts.bench_repository import BenchRepository


@dataclass(frozen=True)
class BenchDomain:
    database: BenchRepository
    cases: CaseQueries               # read: find, list, exists, evidence, evidence_files
    runs: RunQueries                 # read: find, list, result, score
    create_case: CreateCase
    update_case: UpdateCase
    archive_case: ArchiveCase
    import_cases: ImportCases
    export_cases: ExportCases
    upload_case_evidence: UploadCaseEvidence
    start_run: StartRun
    execute_run: ExecuteRun
    launch_run: LaunchRun


def register(database: BenchRepository, evidences: EvidenceService) -> BenchDomain:
    """`evidences` is the root folder of the bench evidence (one folder per case)."""
    cases = CaseQueries(database, evidences)
    create, update = CreateCase(database, cases), UpdateCase(database, cases)
    start, execute = StartRun(database, cases), ExecuteRun(database, cases)
    return BenchDomain(
        database=database, cases=cases, runs=RunQueries(database, cases),
        create_case=create, update_case=update, archive_case=ArchiveCase(database, cases),
        import_cases=ImportCases(cases, create, update), export_cases=ExportCases(cases),
        upload_case_evidence=UploadCaseEvidence(cases),
        start_run=start, execute_run=execute, launch_run=LaunchRun(start, execute),
    )
