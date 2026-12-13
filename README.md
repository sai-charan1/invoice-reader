# Freight invoice reader

Reads carrier invoices and rate confirmations (PDF, or a scan as PNG, JPG or TIFF) and returns the invoice number, dates, parties, load references, total and charge lines. Every value comes with the line it was read from, so a person can check it in one glance. Anything the reader is unsure about is marked "Needs review" instead of being guessed.

Drop in a batch and each invoice is checked against the rate confirmation for the same load: what was billed, what was agreed, how far apart they are, and which charges (detention, lumper, layover and so on) are not on the rate confirmation. Duplicates are caught by invoice number and by load reference plus amount.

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
| POST | `/api/v1/review` | Re-checks documents after an edit and compares them with each other (rate confirmation match, duplicates) |
| POST | `/api/v1/export?format=xlsx\|csv` | Takes documents, returns `invoices.xlsx` or `invoices.csv` |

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

## Working a batch

- The strip along the top shows files, how many need review, the total billed, the amount over the rate confirmations, possible duplicates and invoices with nothing to be checked against.
- Filter the file list to what needs review. J and K move between files.
- Wrong value? Press Edit on it (or F2), type the right one, press Enter. Every check runs again. Edited values are marked "edited" and carried into the export.
- A value that was not found can be entered by hand. If an invoice has no load, PRO, BOL or PO number, enter the load number and it is matched.
- "Copy a note to the carrier" writes a short, factual note for an overbilled invoice: what was billed, what was agreed, and which charges are not on the rate confirmation.
- "Mark as checked" is for a document you have looked at and accept. It leaves the review queue and the export records that a person checked it.
- Remove a file with × and undo it from the message that appears.
- Download everything as a spreadsheet or a CSV.

## What it checks

An invoice is marked "Needs review" when the invoice number, date or total is missing, when the charge lines do not add up to the total, when no charge lines were found, or when the text came from OCR. A rate confirmation is checked for a load number and an agreed rate. The vendor name taken from the top of the page is noted, not flagged.

Across the batch, an invoice is also marked when it is over or under the rate confirmation for its load, when two rate confirmations for one load disagree, or when it looks like a duplicate of another. An invoice with no rate confirmation open is shown as "not checked", not as an error.

What it does not do: it does not look at proof of delivery, weights or contract rate tables, and it cannot tell whether an extra charge was legitimate. It shows what is not on the rate confirmation; deciding is up to a person.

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
