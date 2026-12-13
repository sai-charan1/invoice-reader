"""Label patterns used to find fields. Each pattern captures the value after a label."""

from __future__ import annotations

import re

from .dates import DATE
from .money import MONEY

ID = r"([A-Z0-9][A-Z0-9\-/]{2,})"
_DIGITS_ID = r"([A-Z0-9\-]*\d[A-Z0-9\-]{1,})"

# (field name, pattern). For each field the first line that matches wins; patterns are tried in order.
SIMPLE: list[tuple[str, re.Pattern[str]]] = [
    ("invoice_number", re.compile(r"\b(?:invoice|inv)\s*(?:no\.?|number|num\.?|#|id)\s*[:#]?\s*" + ID, re.I)),
    ("invoice_number", re.compile(r"^\s*invoice\s*:\s*" + ID, re.I)),
    ("invoice_number", re.compile(r"^\s*invoice\s+([A-Z0-9][A-Z0-9\-/]*\d[A-Z0-9\-/]*)\s*$", re.I)),
    ("invoice_number", re.compile(r"^\s*(INV[-\s]?\d[A-Z0-9\-/]*)\s*$", re.I)),
    ("invoice_date", re.compile(r"\b(?:invoice|inv)\s*date\s*[:\-]?\s*" + DATE, re.I)),
    ("invoice_date", re.compile(r"^\s*date\s*[:\-]?\s*" + DATE, re.I)),
    ("due_date", re.compile(r"\b(?:due\s*date|payment\s*due|date\s*due|due\s*on)\s*[:\-]?\s*" + DATE, re.I)),
    ("terms", re.compile(r"\b(?:payment\s*)?terms\s*[:\-]?\s*(net\s*\d+|due\s*on\s*receipt|\d+\s*days?)", re.I)),
    ("pro_number", re.compile(r"\bPRO\b\s*(?:no\.?|number|#)?\s*[:#]?\s*([A-Z0-9\-]*\d[A-Z0-9\-]{3,})", re.I)),
    (
        "bol_number",
        re.compile(
            r"\b(?:BOL|B/L|bill\s*of\s*lading)\s*(?:no\.?|number|#)?\s*[:#]?\s*([A-Z0-9\-]*\d[A-Z0-9\-]{2,})", re.I
        ),
    ),
    (
        "load_number",
        re.compile(
            r"\b(?:load|shipment|order)\s*(?:no\.?|number|num\.?|#|id|ref(?:erence)?)\s*[:#]?\s*" + _DIGITS_ID, re.I
        ),
    ),
    ("load_number", re.compile(r"\b(?:reference|ref)\s*(?:no\.?|number|num\.?|#|id)?\s*[:#]\s*" + _DIGITS_ID, re.I)),
    ("po_number", re.compile(r"\bP\.?O\.?\s*(?:no\.?|number|#)\s*[:#]?\s*" + _DIGITS_ID, re.I)),
    ("origin", re.compile(r"^\s*(?:origin|pick\s*-?up|shipper)\s*[:\-]\s*(.+\S)", re.I)),
    ("destination", re.compile(r"^\s*(?:destination|deliver(?:y)?|consignee)\s*[:\-]\s*(.+\S)", re.I)),
    ("carrier_mc", re.compile(r"\bMC\s*(?:no\.?|number|#)?\s*[:#]?\s*(\d{4,8})\b", re.I)),
    (
        "carrier_dot",
        re.compile(
            r"\bUS\s*DOT\s*(?:no\.?|number|#)?\s*[:#]?\s*(\d{4,9})\b|\bDOT\s*(?:no\.?|number|#)\s*[:#]?\s*(\d{4,9})\b",
            re.I,
        ),
    ),
]

# Total labels in priority order. A "balance due" beats a bare "total". The last hit of the best group wins.
TOTAL_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\b(?:total\s*amount\s*due|total\s*due|amount\s*due|balance\s*due)\b[^\d\-($]*(" + MONEY + ")", re.I),
    re.compile(
        r"\b(?:total\s*carrier\s*pay|carrier\s*pay|total\s*rate|all\s*-?\s*in\s*rate|flat\s*rate|agreed\s*rate)\b"
        r"[^\d\-($]*(" + MONEY + ")",
        re.I,
    ),
    re.compile(
        r"\b(?:invoice\s*total|grand\s*total|total\s*invoice|total\s*charges?|total\s*amount)\b[^\d\-($]*("
        + MONEY
        + ")",
        re.I,
    ),
    re.compile(r"^\s*total\b[^\d\-($]*(" + MONEY + r")(?:\s+(?:USD|CAD))?\s*$", re.I),
]

# Labels that start a party block: the value is on the same line or the next one.
VENDOR_LABELS = ["remit\\s*to", "pay\\s*to", "from", "carrier"]
BILL_TO_LABELS = ["bill\\s*to", "customer", "sold\\s*to"]

RATE_CONFIRMATION = re.compile(r"rate\s*con(?:firmation|f)?\b|load\s*confirmation|carrier\s*confirmation", re.I)
HEADING = re.compile(r"^\s*(invoice|rate\s*confirmation|bill\s*of\s*lading)\b", re.I)

# Lines that are totals or payments, not charges.
NOT_AN_ITEM = re.compile(
    r"\b(sub\s*-?\s*total|total|balance|amount\s*due|paid|payment|deposit|credit\s*card|"
    r"invoice\s*(?:no|number|date|#)|due\s*date|page\s+\d+)\b",
    re.I,
)
CURRENCY_TAIL = re.compile(r"\s+(?:USD|CAD|US\$)\s*$", re.I)
AMOUNT_AT_END = re.compile(r"(" + MONEY + r")\s*$")
TRAILING_NUM = re.compile(r"(?:\s+(?:" + MONEY + r"|\d+(?:\.\d+)?%?|\d+))+\s*$")
UNIT_TAIL = re.compile(r"(?:\s+(?:@|x|hrs?|hours?|days?|miles?|mi|pcs|plts?|pallets?|stops?))+\s*$", re.I)
