"""Dates as printed on US invoices."""

from __future__ import annotations

from datetime import datetime

# A pattern that finds a date in a line; the formats below turn it into ISO.
DATE = (
    r"(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}-\d{2}-\d{2}"
    r"|[A-Za-z]{3,9}\.?\s+\d{1,2},?\s+\d{4}|\d{1,2}[ -][A-Za-z]{3,9}[ -]\d{2,4})"
)

_FORMATS = (
    "%m/%d/%Y",
    "%m/%d/%y",
    "%m-%d-%Y",
    "%m-%d-%y",
    "%Y-%m-%d",
    "%b %d, %Y",
    "%b %d %Y",
    "%B %d, %Y",
    "%B %d %Y",
    "%b. %d, %Y",
    "%d-%b-%Y",
    "%d %b %Y",
    "%d %B %Y",
    "%d-%b-%y",
)


def normalize_date(text: str) -> str:
    """Return YYYY-MM-DD. Numeric dates are read month first, as on US invoices.

    A date that matches no known format is returned as printed rather than guessed.
    """
    s = text.strip().rstrip(".")
    for fmt in _FORMATS:
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            continue
    return s
