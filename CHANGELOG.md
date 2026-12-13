# Changelog

## 1.0.0

- Restructured into a package with `extract`, `parse`, `export` and `api` modules.
- New web app: green-bar paper view, ledger of values, a trace from each value to its source line, drag and drop, spreadsheet download.
- Rate confirmations are read alongside invoices.
- Scans are read with OCR and always marked for review.
- API with per-file errors, size, count and page limits, and security headers.
- Dockerfile (non-root), docker-compose, GitHub Actions CI, pre-commit, Dependabot.
- 60 tests plus 7 browser tests; ruff and strict mypy clean.

## 0.1.0

- First prototype: flat script, 21 tests.
