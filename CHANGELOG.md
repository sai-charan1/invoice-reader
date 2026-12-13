# Changelog

## 1.1.0

- Each invoice is checked against the rate confirmation for the same load, with the difference and the charges that are not on the rate confirmation.
- Duplicate detection by invoice number, and by load reference plus total.
- Edit any value or charge, or enter a missing one by hand; every check reruns, and edits are marked and exported.
- "Mark as checked", file filter, batch summary, remove with undo, copy a note to the carrier, due date countdown, J and K navigation.
- CSV export, and match, difference and "checked" columns in the spreadsheet.
- Large drops are sent in batches instead of being refused.
- Fixed: the e2e extra now includes the accessibility scanner, and unit-test runs no longer collect browser tests.
- Fixed: an invoice marked for review no longer also says it was read cleanly.
- Fixed: keyboard focus ring was invisible; line numbers and stamps had low contrast.
- 90 backend tests and 33 browser tests, including an accessibility scan.

## 1.0.0

- Restructured into a package with `extract`, `parse`, `export` and `api` modules.
- New web app: green-bar paper view, ledger of values, a trace from each value to its source line, drag and drop, spreadsheet download.
- Rate confirmations are read alongside invoices.
- Scans are read with OCR and always marked for review.
- API with per-file errors, size, count and page limits, and security headers.
- Dockerfile (non-root), docker-compose, GitHub Actions CI, pre-commit, Dependabot.
- 90 tests; ruff and strict mypy clean.

## 0.1.0

- First prototype: flat script, 21 tests.
