# Data and security

The repository is public. ING evidence is C3 confidential.

## Never in the repository

- Real ING data of any kind: evidence, control documents, parse output of real evidence,
  names of real people or systems taken from them.
- Secrets: `.env` and its variants, service-account keys (JSON), tokens, API keys.
- Logs, documents (PDF, Word, Excel, `.msg`), ZIPs, anything under `storage/`.
- Notebook outputs (they can hold real data): clear all outputs before committing.

`.gitignore` keeps most of it out; `tests/Feature/test_repository_hygiene.py` fails when
secrets, documents or notebook outputs are committed anyway. Do not weaken either.

## Fake data

The only PDF in tests is made by `tests/sample_pdf.py`, with made-up names and `example.com`
addresses, marked `SAMPLE`.

## Handling evidence in code

- Evidence stays in the configured bucket and BigQuery dataset (EU). Never send it anywhere
  else, never put its content in logs.
- Keep the SHA-256 of every parsed file (it is in the JSON and the results table), so a
  result can be proven against the file.
- Google credentials come from the environment (the Workbench's service account, or
  `gcloud auth application-default login`), never from code or committed files.
- Treat every PDF as untrusted input: keep the PDF packages pinned and updated, check
  advisories before a release (`pip-audit`).
