# evidence-storage Specification

## Purpose

Read evidence files of a case and write the parse output next to them, in a Google Cloud
Storage bucket at the bank or in a local folder without the cloud. Implemented behind the
`EvidenceStorage` contract by `GcsEvidenceStorage` and `LocalEvidenceStorage`, picked by
`KCT_EVIDENCE_DRIVER`.

## Requirements

### Requirement: Storage picked from settings
The storage SHALL be the bucket `KCT_BUCKET` when `KCT_EVIDENCE_DRIVER=gcs`, and the folder
`KCT_LOCAL_EVIDENCE_ROOT` when it is `local` (the default). Any other value MUST fail with
`StorageConfigurationError`.

#### Scenario: Bucket missing
- **WHEN** the driver is `gcs` and `KCT_BUCKET` is empty
- **THEN** start-up fails with `StorageConfigurationError` naming `KCT_BUCKET`

### Requirement: Listing the files of a case
Listing a prefix (for example `KC-0472/`) SHALL return the files that a parser can read,
sorted, without the files KCT wrote itself (anything inside a `*.structure/` folder).

#### Scenario: Outputs are not listed
- **WHEN** `KC-0472/` holds `EV-07.pdf` and `EV-07.structure/attachments/1_x.pdf`
- **THEN** only `KC-0472/EV-07.pdf` is listed

### Requirement: Output next to the evidence
The output of `KC-0472/EV-07.pdf` SHALL be written to `KC-0472/EV-07.structure/`:
`structure.json`, plus the pictures and embedded files it names. The folder MUST be
emptied first, so nothing of an earlier parse stays.

#### Scenario: Parsing again
- **WHEN** a file is parsed again after a change
- **THEN** the folder holds only the files of the new parse

### Requirement: Missing files and unsafe paths
Reading a path that does not exist SHALL raise `EvidenceNotFound`. The local storage MUST
refuse paths that point outside its folder.

#### Scenario: Path outside the folder
- **WHEN** a local path is `../secret.pdf`
- **THEN** it fails with `EvidenceNotFound`

### Requirement: File addresses
Every stored file SHALL have an address for people and for the results: `gs://bucket/path`
in the bucket, the full file path locally.

#### Scenario: Bucket address
- **WHEN** the bucket is `kct-evidence` and the path `KC-0472/EV-07.pdf`
- **THEN** the address is `gs://kct-evidence/KC-0472/EV-07.pdf`
