# evidence-api Specification

## Purpose

Let another application list, parse and read evidence over HTTP, with the same actions the
notebooks use. Routes in `routes/api.py`, controller `EvidenceController`, error codes in
`app/Http/exception_handlers.py`. Docs at `/docs` while it runs (`./kct.sh api`).

## Requirements

### Requirement: Endpoints
The API SHALL offer, under `/api/v1`:
- `GET /health`: `{"status": "ok"}`
- `GET /evidence/files?prefix=KC-0472/`: the files that can be parsed
- `POST /evidence/parse` with `{"case_id": "KC-0472", "path": "KC-0472/EV-07.pdf"}`: parses
  the file and returns the result (case id, file, addresses, time, JSON)
- `GET /evidence/results/{case_id}`: every result of the case, oldest first

#### Scenario: Parse over HTTP
- **WHEN** `POST /api/v1/evidence/parse` is called for an existing PDF
- **THEN** the answer is 200 with the result and its `output_uri`

### Requirement: Errors as status codes
Errors SHALL come back as `{"detail": "<message>"}` with: 404 file not found, 415 file type
not supported, 422 file not readable, 500 storage or BigQuery settings wrong. Only 500 MUST
be written to the log as an error.

#### Scenario: Missing file
- **WHEN** the path does not exist
- **THEN** the answer is 404 with a message naming the path

#### Scenario: Wrong settings
- **WHEN** the bucket is not set
- **THEN** the answer is 500 and the error is logged
