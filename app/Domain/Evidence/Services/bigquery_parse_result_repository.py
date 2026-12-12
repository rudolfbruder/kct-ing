"""BigQueryParseResultRepository: one row per parsed file in a BigQuery table (google-cloud-bigquery).

The table (default `evidences`) is made by the migrations (database/migrations/, ./kct.sh migrate):

    case_id STRING, file STRING, file_uri STRING, output_uri STRING, sha256 STRING,
    parsed_at TIMESTAMP, document JSON,
    and the summary columns of DocumentSummaryData (migration 008): domain, kind, title, ...

Rows written before version 3 of the JSON have no summary and a document of version 2; they
are not read back (parse the file again to get it in the new form).

Rows are added with the streaming API (insert_rows_json), so they can be read at once. Parsing
a file again adds a new row; for_case(case_id) gives every row, oldest first, and
parsed_files() the newest row of every file, without the JSON (so the query stays cheap).
"""
from __future__ import annotations

import json
from typing import List

from app.Domain.Evidence.Data.document_summary import DocumentSummaryData
from app.Domain.Evidence.Data.spreadsheet_document import SPREADSHEET_SCHEMA
from app.Domain.Evidence.Data.structured_document import SCHEMA

# The schemas read back: documents (PDF, Word, email) and workbooks. Older rows (version 2) are not.
READ_SCHEMAS = [SCHEMA, SPREADSHEET_SCHEMA]

from app.Domain.Evidence.Contracts.parse_result_repository import ParseResultRepository
from app.Domain.Evidence.Data.evidence_status import ParsedFileData
from app.Domain.Evidence.Data.parse_result import ParseResultData
from app.Domain.Evidence.Exceptions import StorageConfigurationError


# The summary's columns, as named in BigQuery (migration 008).
SUMMARY_COLUMNS = [field.alias or name for name, field in DocumentSummaryData.model_fields.items()]


class BigQueryParseResultRepository(ParseResultRepository):
    def __init__(self, dataset: str, table: str, project: str = "", location: str = "EU", client=None) -> None:
        if not dataset:
            raise StorageConfigurationError("KCT_BQ_DATASET is empty: set the BigQuery dataset for the results")
        self.dataset, self.table, self.project, self.location = dataset, table, project, location
        self._client = client

    @property
    def client(self):
        if self._client is None:
            from google.cloud import bigquery

            self._client = bigquery.Client(project=self.project or None, location=self.location)
        return self._client

    @property
    def table_id(self) -> str:
        dataset = self.dataset if "." in self.dataset else f"{self.client.project}.{self.dataset}"
        return f"{dataset}.{self.table}"

    def save(self, result: ParseResultData) -> None:
        # The summary's fields are columns of their own, next to the JSON.
        row = result.model_dump(mode="json", by_alias=True, exclude={"summary"})
        row["document"] = json.dumps(row["document"], ensure_ascii=False)
        if result.summary is not None:
            row.update(result.summary.model_dump(mode="json", by_alias=True))
        errors = self.client.insert_rows_json(self.table_id, [row])
        if errors:
            raise StorageConfigurationError(f"BigQuery refused the row (did ./kct.sh migrate run?): {errors}")

    def for_case(self, case_id: str) -> List[ParseResultData]:
        from google.cloud import bigquery

        summary_columns = ", ".join(f"`{name}`" for name in SUMMARY_COLUMNS)
        query = (f"SELECT case_id, file, file_uri, output_uri, sha256, parsed_at, TO_JSON_STRING(document) AS document, "
                 f"{summary_columns} FROM `{self.table_id}` "
                 f"WHERE case_id = @case_id AND `schema` IN UNNEST(@schemas) ORDER BY parsed_at")
        config = bigquery.QueryJobConfig(query_parameters=[
            bigquery.ScalarQueryParameter("case_id", "STRING", case_id),
            bigquery.ArrayQueryParameter("schemas", "STRING", READ_SCHEMAS),
        ])
        return [self._result(row) for row in self.client.query(query, job_config=config).result()]

    @staticmethod
    def _result(row) -> ParseResultData:
        summary = {name: row[name] for name in SUMMARY_COLUMNS}
        if summary["sent_at"] is not None and not isinstance(summary["sent_at"], str):
            summary["sent_at"] = summary["sent_at"].strftime("%Y-%m-%dT%H:%M:%SZ")
        return ParseResultData(case_id=row["case_id"], file=row["file"], file_uri=row["file_uri"],
                               output_uri=row["output_uri"], sha256=row["sha256"],
                               parsed_at=row["parsed_at"].isoformat(), document=json.loads(row["document"]),
                               summary=DocumentSummaryData(**summary))

    def parsed_files(self) -> List[ParsedFileData]:
        # Only the small columns: BigQuery charges by the columns read, and the JSON is the big one.
        query = (f"SELECT case_id, file, output_uri, parsed_at, kind, title, attachment_count, not_parsed_count "
                 f"FROM `{self.table_id}` WHERE TRUE "
                 f"QUALIFY ROW_NUMBER() OVER (PARTITION BY file ORDER BY parsed_at DESC) = 1 ORDER BY file")
        return [ParsedFileData(case_id=row["case_id"], file=row["file"], output_uri=row["output_uri"],
                               parsed_at=row["parsed_at"].isoformat(), kind=row.get("kind"), title=row.get("title"),
                               attachment_count=row.get("attachment_count"),
                               not_parsed_count=row.get("not_parsed_count"))
                for row in self.client.query(query).result()]
