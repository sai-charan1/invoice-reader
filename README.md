# Freight invoice reader

Reads carrier invoices and rate confirmations (PDF, or a scan as PNG, JPG or TIFF) and returns the invoice number, dates, parties, load references, total and charge lines. Every value comes with the line it was read from, so a person can check it in one glance. Anything the reader is unsure about is marked "Needs review" instead of being guessed.

It is rule-based. There is no language model in the loop, so the same file always gives the same answer and nothing leaves your machine.

**Status:** tested on generated invoices in ten different layouts, including a scan, a rate confirmation, a credit memo and a mismatched total. It has not been run on any real broker's files yet. Expect some layouts to need a new rule, and check every "Needs review" row by hand.

## Run it

```bash
pip install .            # Python 3.10 or newer
freight-invoice-reader serve
```

Open http://127.0.0.1:8000, drop files on the page or press "Read a sample invoice". Hover a value in the right-hand panel and the line it came from lights up on the paper.

Scans need Tesseract and Poppler (`apt install tesseract-ocr poppler-utils`). Text PDFs do not.

With Docker:

```bash
docker compose up --build
```

From the command line, to a spreadsheet:

```bash
freight-invoice-reader read ./invoices -o invoices.xlsx
```

The spreadsheet has three sheets: Invoices (one row per file, review rows highlighted), Charge lines, and Where each value came from.

## API

| Method | Path | What it does |
|---|---|---|
| GET | `/api/v1/health` | Version and whether OCR is available |
| POST | `/api/v1/extract` | Multipart upload of `files`, returns documents and per-file errors |
| GET | `/api/v1/sample` | Reads the bundled sample invoice |
| POST | `/api/v1/export` | Takes documents from `extract`, returns `invoices.xlsx` |

Interactive docs are at `/docs`.

## Settings

Environment variables, all optional.

| Variable | Default | Meaning |
|---|---|---|
| `FIR_MAX_UPLOAD_MB` | 15 | Largest single file |
| `FIR_MAX_FILES` | 25 | Files per request |
| `FIR_MAX_PAGES` | 20 | Pages read per scanned PDF |
| `FIR_OCR_TIMEOUT_S` | 60 | Seconds allowed per page of OCR |
| `FIR_OCR_DPI` | 300 | Resolution used for scanned PDFs |
| `FIR_LOG_LEVEL` | INFO | Log level |

## What it checks

An invoice is marked "Needs review" when the invoice number, date or total is missing, when the charge lines do not add up to the total, when no charge lines were found, or when the text came from OCR. A rate confirmation is checked for a load number and an agreed rate. The vendor name taken from the top of the page is noted, not flagged.

## Develop

```bash
make install   # editable install with dev tools
make check     # ruff, mypy (strict) and tests with a 90% coverage floor
make e2e       # browser tests (installs Chromium)
make samples   # regenerate the sample PDFs in samples/
```

Layout and design choices are in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Security notes are in [SECURITY.md](SECURITY.md).

## Licence

MIT.
