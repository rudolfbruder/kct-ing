"""EvidenceServiceProvider: builds the evidence domain once (Laravel: a service provider).

Which storage and which results table are used comes from the settings:

    KCT_EVIDENCE_DRIVER   local (a folder, default) | gcs (KCT_BUCKET)
    KCT_RESULTS_DRIVER    memory (nothing kept, default) | bigquery (KCT_BQ_DATASET, KCT_BQ_TABLE)
"""
from __future__ import annotations

from dataclasses import dataclass

from app.Domain.Evidence.Actions.download_evidence import DownloadEvidence
from app.Domain.Evidence.Actions.parse_case import ParseCase
from app.Domain.Evidence.Actions.parse_evidence import ParseEvidence
from app.Domain.Evidence.Contracts.evidence_storage import EvidenceStorage
from app.Domain.Evidence.Contracts.parse_result_repository import ParseResultRepository
from app.Domain.Evidence.Exceptions import StorageConfigurationError
from app.Domain.Evidence.Parsers.Email.email_evidence_input_parser import EmailEvidenceInputParser
from app.Domain.Evidence.Parsers.Pdf.pdf_evidence_input_parser import PdfEvidenceInputParser
from app.Domain.Evidence.Parsers.Spreadsheet.spreadsheet_evidence_input_parser import SpreadsheetEvidenceInputParser
from app.Domain.Evidence.Parsers.Word.word_evidence_input_parser import WordEvidenceInputParser
from app.Domain.Evidence.Queries.evidence_queries import EvidenceQueries
from app.Domain.Evidence.Services.attachment_resolver import AttachmentResolver
from app.Domain.Evidence.Services.anchored_text_renderer import AnchoredTextRenderer
from app.Domain.Evidence.Services.citation_resolver import CitationResolver
from app.Domain.Evidence.Services.content_file_type_detector import ContentFileTypeDetector
from app.Domain.Evidence.Services.document_summariser import DocumentSummariser
from app.Domain.Evidence.Services.evidence_units import EvidenceUnits
from app.Domain.Evidence.Services.locator_labels import LocatorLabels
from app.Domain.Evidence.Services.quote_normaliser import QuoteNormaliser
from app.Domain.Evidence.Services.evidence_parsers import EvidenceParsers
from app.Support.config import Settings


@dataclass(frozen=True)
class EvidenceDomain:
    storage: EvidenceStorage
    results: ParseResultRepository
    parsers: EvidenceParsers           # one EvidenceInputParser per kind of file
    queries: EvidenceQueries           # kct.evidence.queries.files("KC-0472/")
    parse_evidence: ParseEvidence      # kct.evidence.parse_evidence.execute("KC-0472", "KC-0472/EV-07.pdf")
    parse_case: ParseCase              # kct.evidence.parse_case.execute("IAM", "KC-0472")
    download_evidence: DownloadEvidence  # kct.evidence.download_evidence.execute("IAM/KC-0472/EV-07.pdf")


def register(config: Settings, storage: EvidenceStorage = None, results: ParseResultRepository = None) -> EvidenceDomain:
    storage = storage or make_storage(config)
    results = results or make_results(config)
    parsers = EvidenceParsers([PdfEvidenceInputParser(), WordEvidenceInputParser(), EmailEvidenceInputParser(),
                               SpreadsheetEvidenceInputParser()])
    detector = ContentFileTypeDetector()
    attachments = AttachmentResolver(parsers, detector, config.max_attachment_depth, config.max_attachment_bytes)
    citations = CitationResolver(EvidenceUnits(), LocatorLabels(), QuoteNormaliser())
    queries = EvidenceQueries(parsers, storage, results, AnchoredTextRenderer(), citations)
    parse_evidence = ParseEvidence(parsers, detector, attachments, DocumentSummariser(), storage, results)
    return EvidenceDomain(storage=storage, results=results, parsers=parsers, queries=queries,
                          parse_evidence=parse_evidence,
                          parse_case=ParseCase(queries, parse_evidence),
                          download_evidence=DownloadEvidence(storage, config.downloads_dir))


def make_storage(config: Settings) -> EvidenceStorage:
    if config.evidence_driver == "gcs":
        from app.Domain.Evidence.Services.gcs_evidence_storage import GcsEvidenceStorage

        return GcsEvidenceStorage(config.bucket, config.gcp_project)
    if config.evidence_driver == "local":
        from app.Domain.Evidence.Services.local_evidence_storage import LocalEvidenceStorage

        return LocalEvidenceStorage(config.local_evidence_root)
    raise StorageConfigurationError(f"KCT_EVIDENCE_DRIVER must be local or gcs, got {config.evidence_driver!r}")


def make_results(config: Settings) -> ParseResultRepository:
    if config.results_driver == "bigquery":
        from app.Domain.Evidence.Services.bigquery_parse_result_repository import BigQueryParseResultRepository

        return BigQueryParseResultRepository(config.bq_dataset, config.bq_table, config.gcp_project, config.bq_location)
    if config.results_driver == "memory":
        from app.Domain.Evidence.Services.memory_parse_result_repository import MemoryParseResultRepository

        return MemoryParseResultRepository()
    raise StorageConfigurationError(f"KCT_RESULTS_DRIVER must be memory or bigquery, got {config.results_driver!r}")
