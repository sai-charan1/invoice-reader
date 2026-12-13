"""Money amounts as printed on invoices."""

from __future__ import annotations

import re

# 1,234.56  $1,234.56  -12.10  (45.00)
MONEY = r"-?\(?\$?\s*[\d,]+\.\d{2}\)?"


def parse_money(text: str) -> float | None:
    """Parse "$1,832.50", "-12.10" or "(45.00)". Brackets mean a credit. Returns None if there are no digits."""
    s = text.strip()
    negative = s.startswith("-") or (s.startswith("(") and s.endswith(")"))
    digits = re.sub(r"[^\d.]", "", s)
    if not digits:
        return None
    value = float(digits)
    return -value if negative else value
