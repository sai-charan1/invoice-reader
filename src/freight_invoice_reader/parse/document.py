"""Build a Document from lines of text and say what a person should double-check."""

from __future__ import annotations

from collections.abc import Sequence

from ..models import Document, Line, ReadMethod
from .fields import find_letterhead, find_party, find_simple, find_total
from .items import find_items
from .patterns import BILL_TO_LABELS, RATE_CONFIRMATION, VENDOR_LABELS

TOLERANCE = 0.01


def parse_lines(lines: Sequence[Line], filename: str, method: ReadMethod = "text") -> Document:
    doc = Document(filename=filename, method=method, lines=list(lines))
    if any(RATE_CONFIRMATION.search(line.text) for line in lines[:8]):
        doc.kind = "rate confirmation"

    doc.fields.update(find_simple(lines))
    if total := find_total(lines):
        doc.fields["total"] = total

    vendor = find_party(lines, VENDOR_LABELS)
    if vendor is None and (vendor := find_letterhead(lines)):
        doc.notes.append("Vendor name taken from the top line of the page.")
    if vendor:
        doc.fields["vendor"] = vendor
    if bill_to := find_party(lines, BILL_TO_LABELS):
        doc.fields["bill_to"] = bill_to

    used = {(f.page, f.line) for key, f in doc.fields.items() if key != "vendor"}
    doc.items = find_items(lines, used)

    _check(doc)
    return doc


def _check(doc: Document) -> None:
    """Record anything that could change a number. Nothing is corrected silently."""
    if doc.kind == "rate confirmation":
        required: tuple[tuple[str, str], ...] = (("load_number", "load number"), ("total", "agreed rate"))
    else:
        required = (("invoice_number", "invoice number"), ("invoice_date", "invoice date"), ("total", "total"))
    for key, label in required:
        if key not in doc.fields:
            doc.warnings.append(f"No {label} found.")

    total = doc.total
    if total is not None and doc.items and abs(doc.items_sum - total) > TOLERANCE:
        doc.warnings.append(f"Line items add up to {doc.items_sum:,.2f} but the total reads {total:,.2f}.")
    if total is not None and not doc.items and doc.kind == "invoice":
        doc.warnings.append("No charge lines found.")
    if doc.method == "ocr":
        doc.warnings.append("Read from a scan (OCR); check digits against the page.")


def recheck(doc: Document) -> Document:
    """Work out the warnings again from the document as it now stands, for example after an edit."""
    doc.warnings = []
    _check(doc)
    return doc
