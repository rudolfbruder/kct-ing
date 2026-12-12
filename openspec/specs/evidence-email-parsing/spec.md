# evidence-email-parsing Specification

## Purpose

Read Outlook (`.msg`) and standard (`.eml`) emails into the evidence JSON, without AI.

## Requirements

### Requirement: Header fields
An email SHALL give `from`, `to`, `cc`, `subject`, `sent_at` (UTC), `message_id` and, when
present, `bcc`, `received_at`, `in_reply_to` and `importance`.

#### Scenario: Approval email
- **WHEN** `EV-04_approval.msg` is parsed, sent by M. Kral to J. Novak on 2026-03-31 16:50 CEST
- **THEN** `email.from` names M. Kral, `email.to` J. Novak, and `sent_at` is `2026-03-31T14:50:00Z`

### Requirement: Body as blocks
The body SHALL become blocks of the body part: headings, paragraphs, tables and inline
pictures in reading order. An HTML body SHALL also be saved as `body.html`.

#### Scenario: HTML body with a table and a screenshot
- **WHEN** the body holds a paragraph, a table of three users and an inline screenshot
- **THEN** the body part has a paragraph block, a table block with three rows, and an image block with its sha256

#### Scenario: Plain text only
- **WHEN** the email has no HTML body
- **THEN** each paragraph of the text becomes a paragraph block

### Requirement: Attached emails
An email attached to an email SHALL be parsed as an email attachment of its own.

#### Scenario: Forwarded approval
- **WHEN** `EV-04.msg` has the original approval email attached as an Outlook item
- **THEN** attachment `a1` has an email document with its own sender, date and body

### Requirement: Emails that cannot be read
Signed or encrypted emails, and emails whose body is only RTF, SHALL be reported with a
warning or `parsed: false`, never as a crash.

#### Scenario: Encrypted email
- **WHEN** an encrypted `.msg` is parsed
- **THEN** the header fields that are readable are given
- **AND** a warning says the body is encrypted
