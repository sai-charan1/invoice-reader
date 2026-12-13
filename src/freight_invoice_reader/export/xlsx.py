"""The spreadsheet: one row per file, every value traceable to its source line."""

from __future__ import annotations

import csv
import re
from collections.abc import Sequence
from io import BytesIO, StringIO
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from ..models import Document
from ..review import Review, review_batch

FIELD_COLUMNS = [
    ("invoice_number", "Invoice #"),
    ("invoice_date", "Invoice date"),
    ("due_date", "Due date"),
    ("terms", "Terms"),
    ("vendor", "Vendor"),
    ("bill_to", "Bill to"),
    ("pro_number", "PRO #"),
    ("bol_number", "BOL #"),
    ("load_number", "Load / ref #"),
    ("po_number", "PO #"),
    ("origin", "Origin"),
    ("destination", "Destination"),
    ("carrier_mc", "MC #"),
    ("carrier_dot", "DOT #"),
]
LABELS = {**dict(FIELD_COLUMNS), "total": "Total"}
_HEAD_FONT = Font(bold=True, color="FFFFFF")
_HEAD_FILL = PatternFill("solid", fgColor="12263A")
_REVIEW_FILL = PatternFill("solid", fgColor="FFF2CC")
_MONEY = "#,##0.00"
# A cell that starts with one of these is read as a formula by Excel. Invoice text is untrusted.
_FORMULA_START = re.compile(r"^[=+\-@\t\r]")


def safe(value: object) -> object:
    """Stop text from a document being run as a spreadsheet formula."""
    if isinstance(value, str) and _FORMULA_START.match(value):
        return "'" + value
    return value


def _header(ws: Worksheet, names: Sequence[str], widths: Sequence[int]) -> None:
    ws.append(list(names))
    for cell in ws[1]:
        cell.font, cell.fill = _HEAD_FONT, _HEAD_FILL
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    ws.freeze_panes = "A2"
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w


MATCH_TEXT = {
    "matched": "Matches rate confirmation",
    "over": "Over rate confirmation",
    "under": "Under rate confirmation",
    "no_rate_confirmation": "No rate confirmation in batch",
    "rate_confirmation": "Rate confirmation",
    "not_applicable": "",
}
TAIL_COLUMNS = [
    "Total",
    "Charge lines add up to",
    "Rate confirmation total",
    "Difference",
    "Match",
    "Status",
    "Checked by a person",
    "Notes",
]


def invoice_rows(docs: Sequence[Document], reviews: Sequence[Review]) -> list[list[str | float | None]]:
    rows: list[list[str | float | None]] = []
    for d, r in zip(docs, reviews, strict=True):
        edited = [k for k, f in d.fields.items() if f.edited]
        notes = [*d.warnings, *r.problems, *d.notes]
        if edited:
            notes.append("Edited by a person: " + ", ".join(LABELS.get(k, k) for k in edited) + ".")
        row: list[str | float | None] = [d.filename, d.kind]
        row += [d.fields[k].value if k in d.fields else "" for k, _ in FIELD_COLUMNS]
        row += [
            d.total,
            d.items_sum if d.items else None,
            r.agreed,
            r.difference,
            MATCH_TEXT[r.state],
            "Review" if r.status == "review" else "OK",
            "Yes" if d.checked else "",
            " | ".join(notes),
        ]
        rows.append(row)
    return rows


def to_workbook(docs: Sequence[Document]) -> Workbook:
    reviews = review_batch(docs)
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "Invoices"
    n = len(FIELD_COLUMNS)
    _header(
        ws,
        ["File", "Type", *[c[1] for c in FIELD_COLUMNS], *TAIL_COLUMNS],
        [28, 17, *[16] * n, 12, 14, 14, 12, 26, 9, 11, 70],
    )
    for row, r in zip(invoice_rows(docs, reviews), reviews, strict=True):
        ws.append([safe(v) for v in row])
        if r.status == "review" and not docs[r.index].checked:
            for cell in ws[ws.max_row]:
                cell.fill = _REVIEW_FILL
    for row_cells in ws.iter_rows(min_row=2):
        for cell in row_cells[n + 2 : n + 6]:
            cell.number_format = _MONEY

    items = wb.create_sheet("Charge lines")
    _header(items, ["File", "Description", "Amount", "Page", "Source line (exact text)"], [28, 40, 12, 7, 70])
    for d in docs:
        for it in d.items:
            items.append([safe(d.filename), safe(it.description), it.amount, it.page, safe(it.text)])
    for row_cells in items.iter_rows(min_row=2, min_col=3, max_col=3):
        row_cells[0].number_format = _MONEY

    src = wb.create_sheet("Where each value came from")
    _header(src, ["File", "Field", "Value", "Page", "Source line (exact text)"], [28, 16, 28, 7, 70])
    for d in docs:
        for key, f in d.fields.items():
            src.append([safe(d.filename), LABELS.get(key, key), safe(f.value), f.page, safe(f.text)])
    return wb


def write_workbook(docs: Sequence[Document], out: str | Path) -> Path:
    out = Path(out)
    to_workbook(docs).save(out)
    return out


def workbook_bytes(docs: Sequence[Document]) -> bytes:
    buf = BytesIO()
    to_workbook(docs).save(buf)
    return buf.getvalue()


def csv_bytes(docs: Sequence[Document]) -> bytes:
    """The Invoices sheet as CSV, with the same guard against formulas."""
    buf = StringIO()
    out = csv.writer(buf, lineterminator="\r\n")
    out.writerow(["File", "Type", *[c[1] for c in FIELD_COLUMNS], *TAIL_COLUMNS])
    for row in invoice_rows(docs, review_batch(docs)):
        out.writerow([safe(v) if v is not None else "" for v in row])
    return ("\ufeff" + buf.getvalue()).encode("utf-8")
