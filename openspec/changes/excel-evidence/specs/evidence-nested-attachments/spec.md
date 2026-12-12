# Spec Delta

## ADDED Requirements

### Requirement: Excel inside and around other files
Excel workbooks found inside other files SHALL be parsed like evidence workbooks, and files
embedded in workbooks SHALL be attachments with their sheet and cell, within the same depth
limit.

#### Scenario: Workbook attached to an email
- **WHEN** `EV-21.msg` has `users.xlsx` attached
- **THEN** attachment `a1` is a spreadsheet document with its sheets

#### Scenario: Email embedded in a workbook, PDF attached to it
- **WHEN** `EV-12.xlsx` embeds `approval.msg` at `Review!H11`, which has `CHG-881.pdf` attached
- **THEN** `a1` is the email with location sheet `Review`, anchor `H11`
- **AND** `a1.a1` is the PDF with its pages

#### Scenario: Old Excel inside an email
- **WHEN** an email has `users.xls` (Excel 97) attached
- **THEN** it is saved with `parsed` false and reason old Office format
