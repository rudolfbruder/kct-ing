# Data and security

The repository is public. ING evidence is C3 confidential.

## Never in the repository

- Real ING data of any kind: evidence, control documents, test plans, case JSON from the
  business, exports, AI answers on real data, names of real people or systems taken from them.
- Secrets: `.env` and its variants, service-account keys (JSON), tokens, API keys.
- Databases, logs, documents (PDF, Word, Excel, `.msg`), ZIPs, anything under `storage/`.
- Notebook outputs (they can hold real data): clear all outputs before committing.
- The ING logo (`branding/logo.png`; trademark).

`.gitignore` keeps most of it out (brand files included); `tests/Feature/test_repository_hygiene.py`
fails when secrets, databases, logs, documents or notebook outputs are committed anyway. Do not
weaken either.

## Fake data

- Made by `factories/`, names ending in `_SAMPLE`, people and IDs made up
  (`example.com` addresses). Samples in `docs/samples/` follow the same rule.
- Recordings for replay (`demo/recordings/`) are made on fake data only and hold the model's
  text, never documents.

## Handling evidence in code

- Never write into a folder that may be OneDrive-synced: it uploads to SharePoint. Work on
  temporary copies.
- Never send document content anywhere except the configured AI provider; never put it in
  logs other than `storage/logs/agents.log`.
- Keep SHA-256 of evidence and reports, so a result can be proven against the files it judged.
- Credentials for Google Cloud come from the environment (`gcloud auth application-default
  login`, the Workbench's service account), never from code or committed files.
- The desired results of bench cases are never sent to the AI (see `cases-and-logic.md`).
