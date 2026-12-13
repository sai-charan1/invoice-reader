# Freight Invoice Reader

[![CI](https://github.com/sai-charan1/invoice-reader/actions/workflows/ci.yml/badge.svg)](https://github.com/sai-charan1/invoice-reader/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml)
[![Type checked: mypy strict](https://img.shields.io/badge/types-mypy%20strict-blue.svg)](pyproject.toml)
[![Code style: ruff](https://img.shields.io/badge/code%20style-ruff-261230.svg)](https://github.com/astral-sh/ruff)
[![Licence: MIT](https://img.shields.io/badge/licence-MIT-green.svg)](LICENSE)

Read carrier invoices and rate confirmations, check each invoice against the rate confirmation for the same load, and see exactly which line every value came from.

![An overbilled invoice: the load number is traced from the ledger to its line on the printout, and the panel shows the invoice is $150.00 over the rate confirmation.](docs/images/overbilled.png)

Brokers and freight auditors spend hours comparing what a carrier billed with what was agreed. This tool does the comparison and shows its work. Drop in a batch of PDFs or scans and it tells you which invoices match, which are over or under the agreed rate, which charges were never on the rate confirmation, and which look like duplicates. Anything it is unsure about is marked **Needs review** instead of being guessed.

It is rule-based. There is no language model in the loop, so the same file always gives the same answer, and nothing leaves your machine.

> **Status.** Tested on generated invoices and rate confirmations in a dozen layouts, including a scan, a credit memo and a mismatched total. It has **not** been run on real broker files yet. Expect some layouts to need a new rule, and check every "Needs review" row by hand. See [Limits](#limits).

## Contents

- [What it does](#what-it-does)
- [Quick start](#quick-start)
- [Working a batch](#working-a-batch)
- [How the checks work](#how-the-checks-work)
- [API](#api)
- [Command line](#command-line)
- [Configuration](#configuration)
- [Privacy and security](#privacy-and-security)
- [Development](#development)
- [Limits](#limits)
- [Contributing and licence](#contributing-and-licence)

## What it does

**Reads** invoice and rate-confirmation PDFs, and scans (PNG, JPG, TIFF) through OCR. For each document it returns invoice number, dates, terms, vendor, bill-to, PRO, BOL, load and PO numbers, origin and destination, MC and DOT numbers, the total, and every charge line.

**Shows its source.** Every value carries the page and line it was read from. Hover or focus a value and a line is drawn to its source on the printout. Nothing has to be taken on trust.

**Checks the batch.**

| Check | What you get |
|---|---|
| Invoice against rate confirmation | Billed, agreed, the difference, and which charges (detention, lumper, layover, fuel and similar) are not on the rate confirmation |
| Charge lines against the total | A flag when the lines do not add up |
| Duplicates | Same invoice number, or same load reference and total |
| Conflicting rate confirmations | A flag when two for one load disagree |
| Missing fields | A flag when the invoice number, date or total (or a rate confirmation's load number or rate) cannot be found |
| Scans | Always marked for review, because OCR can misread digits |

**Fits how a person works.** Correct a value in place and every check reruns. Enter a value that was not found. Mark a document as checked. Copy a short note to the carrier for an overbilled invoice. Export the batch to a spreadsheet or CSV.

## Quick start

Needs Python 3.10 or newer.

```bash
git clone https://github.com/sai-charan1/invoice-reader.git
cd invoice-reader
pip install .
freight-invoice-reader serve
```

Open <http://127.0.0.1:8000>. Drop files on the page, or press **Read a sample invoice**.

Scans need [Tesseract](https://github.com/tesseract-ocr/tesseract) and [Poppler](https://poppler.freedesktop.org/):

```bash
sudo apt-get install tesseract-ocr poppler-utils    # Debian and Ubuntu
brew install tesseract poppler                      # macOS
```

Text PDFs need neither. The page tells you whether scans can be read on the server it is talking to.

### Docker

```bash
docker compose up --build
```

The image includes Tesseract and Poppler, runs as a non-root user, and the compose file mounts a read-only filesystem and drops all capabilities.

## Working a batch

1. **Add the rate confirmation and the invoices.** Any order, any number of loads. They are matched by load, PRO, BOL or PO number.
2. **Read the strip along the top.** It shows files, how many need review, the total billed, the amount over the rate confirmations, possible duplicates, and invoices with nothing to be checked against.
3. **Work the queue.** Filter the file list to *Needs review*. `J` and `K` move between files.
4. **Check the source.** Hover or focus a value to see its line. Click a line on the printout to jump to its value.
5. **Fix what was misread.** Press **Edit** on a value (or `F2`), type the right one, press Enter. Edited values are marked and carried into the export. A value that was not found shows **Enter by hand**. An invoice with no load, PRO, BOL or PO number can be matched by entering the load number.
6. **Resolve.** *Mark as checked* takes a document out of the review queue and records in the export that a person looked at it. For an overbilled invoice, *Copy a note to the carrier* writes what was billed, what was agreed and which charges are not on the rate confirmation.
7. **Export.** Download a spreadsheet (Invoices, Charge lines, and Where each value came from) or a CSV.

Removed a file by mistake? The message that appears has an **Undo**.

<p>
  <img src="docs/images/phone.png" alt="The same screen on a phone: summary, file strip, printout and ledger stack in one column." width="260">
</p>

## How the checks work

An invoice and a rate confirmation match when they share a reference number: load, PRO, BOL or PO, compared without case or punctuation, at least three characters. The difference is billed minus agreed.

For an overbilled invoice the tool lists charges that look like extras (detention, layover, lumper, TONU, extra stop, reconsignment, liftgate and so on) and are not also on the rate confirmation at the same amount, and says how much of the difference they explain. It does not decide whether an extra charge was legitimate. That is for a person.

An invoice with no rate confirmation open is shown as *not checked*, not as an error.

An invoice is marked **Needs review** when its invoice number, date or total is missing, when the charge lines do not add up to the total, when no charge lines were found, when the text came from OCR, when it is over or under its rate confirmation, or when it looks like a duplicate. A vendor name taken from the top of the page is noted, not flagged.

Design notes are in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## API

The web app is a client of this API. Interactive docs are served at `/docs`.

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/v1/health` | Version, whether OCR is available, request limits |
| `POST` | `/api/v1/extract` | Multipart upload of `files`. Returns documents, and an error for each file that could not be read |
| `POST` | `/api/v1/review` | Re-checks documents after an edit and compares them with each other |
| `GET` | `/api/v1/sample` | Reads the bundled sample invoice |
| `POST` | `/api/v1/export?format=xlsx` or `csv` | Returns the batch as `invoices.xlsx` or `invoices.csv` |

```bash
# Read two files
curl -s -F files=@rate-confirmation.pdf -F files=@invoice.pdf http://127.0.0.1:8000/api/v1/extract > batch.json

# Compare them (the request body is {"documents": [...]})
python3 -c "import json; print(json.dumps({'documents': json.load(open('batch.json'))['documents']}))" \
  | curl -s -H 'Content-Type: application/json' -d @- http://127.0.0.1:8000/api/v1/review
```

Errors are plain: a file that cannot be read gets its own message in `errors` and does not stop the others. Too many files returns `413`.

## Command line

```bash
freight-invoice-reader read ./invoices -o invoices.xlsx     # a folder, or any number of files
freight-invoice-reader serve --host 0.0.0.0 --port 8000
freight-invoice-reader --version
```

`read` prints how many files were flagged for review and lists any it could not read. It exits non-zero if nothing could be read.

## Configuration

Environment variables, all optional.

| Variable | Default | Meaning |
|---|---|---|
| `FIR_MAX_UPLOAD_MB` | `15` | Largest single file |
| `FIR_MAX_FILES` | `25` | Files per request (the web app sends bigger drops in batches) |
| `FIR_MAX_PAGES` | `20` | Pages read per scanned PDF |
| `FIR_OCR_TIMEOUT_S` | `60` | Seconds allowed per OCR step |
| `FIR_OCR_DPI` | `300` | Resolution used for scanned PDFs |
| `FIR_LOG_LEVEL` | `INFO` | Log level |

## Privacy and security

- Files are read in memory or in a temporary folder with a fixed name, then deleted. **Nothing is stored.**
- The file type comes from the first bytes of the file, never from its name. The uploaded name is only displayed.
- Limits apply to size, files per request, pages per scan and OCR time.
- Every response carries a strict Content-Security-Policy (same-origin scripts and styles only, no inline code), `nosniff`, a no-referrer policy, and `no-store` on API calls.
- Text from documents is untrusted: the page writes it as text, never as markup. In the spreadsheet and CSV, cells starting with `=`, `+`, `-` or `@` are prefixed with a quote so they cannot run as formulas.
- The container runs as a non-root user with a read-only filesystem and no extra capabilities.

**There is no login.** Run it on a private network or behind your own authentication. See [SECURITY.md](SECURITY.md) to report a problem.

## Development

```bash
make install     # editable install with dev and browser-test tools
make check       # ruff, strict mypy, and tests with a 90% coverage floor
make e2e         # browser tests (installs Chromium)
make samples     # regenerate the sample PDFs in samples/
make run         # start the server
```

```text
src/freight_invoice_reader/
  extract/    file type detection, PDF text, OCR
  parse/      fields, charge lines, totals, dates and money
  review.py   checks across documents: rate confirmation match, duplicates
  export/     spreadsheet and CSV
  api/        FastAPI app and the web page (api/static, no build step)
tests/
  unit/ api/ e2e/    parsing, endpoints, and real-browser journeys
  support/           generates the sample documents
```

CI runs lint, type checks and tests on Python 3.10 to 3.13, the browser tests (including an accessibility scan), and a Docker build with a health check.

**Adding a layout.** Add a sample to `tests/support/make_samples.py` that reproduces it, write a failing test, then add or adjust a pattern in `parse/patterns.py`.

## Limits

- Rules are written for US freight paperwork in English. A new carrier layout may need a new pattern.
- Multi-column layouts, handwriting and heavily skewed scans read poorly.
- It compares an invoice with a rate confirmation. It does not read proof of delivery, weights, or contract rate tables, and it cannot tell whether an extra charge was justified.
- Matching needs a reference number the two documents share. Without one, enter it by hand.
- Not yet run on real broker files.

## Contributing and licence

Contributions are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md). Keep invented data in samples and never commit a real invoice. Release notes are in [CHANGELOG.md](CHANGELOG.md).

Released under the [MIT licence](LICENSE).
