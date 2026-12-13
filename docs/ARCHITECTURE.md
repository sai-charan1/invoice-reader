# Architecture

```
upload or path
   |
   v
extract/loader.py    detect type from the first bytes, never from the file name
   |-- pdftext.py    text PDFs via pdfplumber
   `-- ocr.py        scans via pdftoppm and Tesseract, with timeouts
   |
   v   list of Line(page, n, text)
parse/document.py    decide invoice or rate confirmation, run the field rules, run the checks
   |-- fields.py     labelled fields, parties, letterhead vendor, total (patterns in priority order)
   |-- items.py      charge lines
   |-- money.py, dates.py
   v
review.py            batch checks: rate confirmation match, duplicates (needs several documents)
   |
models.Document      fields (each with page and line), items, warnings, notes, status
   |
   |-- export/xlsx.py   workbook, with a guard against spreadsheet formulas
   `-- api/app.py       FastAPI; serves the UI from api/static
```

## How matching works

An invoice and a rate confirmation match when they share a load, PRO, BOL or PO number (compared without punctuation or case, at least three characters). The difference is billed minus agreed. For an overbilled invoice, charges that look like extras (detention, lumper, layover, TONU and similar) and are not also on the rate confirmation at the same amount are listed, with how much of the difference they explain. Two invoices are possible duplicates if they share an invoice number (and vendor, when both are known), or share a reference number and a total.

## Rules

- **Every value keeps its source.** `Found` and `Item` carry page and line, which is what lets the UI draw the trace from a value to its line.
- **Nothing is corrected silently.** If the charge lines and the total disagree, both are shown and the document is marked for review.
- **Missing means missing.** A field that is not found is absent, never filled with a guess.
- **Text from documents is untrusted.** The UI writes it with `textContent`, the spreadsheet prefixes a quote to anything that starts with `=`, `+`, `-` or `@`.

## Web app

One HTML page, one stylesheet and one ES module, with no build step. The fonts (Barlow Semi Condensed and Courier Prime, both OFL) are bundled. A strict Content-Security-Policy allows only same-origin scripts and styles, so the page has no inline script or style.

## Adding a layout

1. Add a sample in `tests/support/make_samples.py` that reproduces the layout.
2. Add a test in `tests/unit/test_parse.py` that fails.
3. Add or adjust a pattern in `parse/patterns.py`.
4. Run `make check`.

## Limits

Rules are written for US freight paperwork in English. Multi-column layouts, handwriting and heavy skew read poorly. A new carrier layout may need a new pattern.
