"""Find single fields: labelled values, parties and the total."""

from __future__ import annotations

import re
from collections.abc import Sequence

from ..models import Found, Line
from .dates import normalize_date
from .patterns import HEADING, SIMPLE, TOTAL_PATTERNS


def find_simple(lines: Sequence[Line]) -> dict[str, Found]:
    """Labelled values such as invoice number, dates, PRO and BOL numbers."""
    out: dict[str, Found] = {}
    for name, pattern in SIMPLE:
        if name in out:
            continue
        for line in lines:
            m = pattern.search(line.text)
            values = [g for g in m.groups() if g] if m else []
            if values:
                value = values[0].strip()
                if name in ("invoice_date", "due_date"):
                    value = normalize_date(value)
                out[name] = Found(value=value, page=line.page, line=line.n, text=line.text)
                break
    return out


def find_party(lines: Sequence[Line], labels: Sequence[str]) -> Found | None:
    """The value after a label such as "Remit To": on the same line, otherwise the next line."""
    for i, line in enumerate(lines):
        for label in labels:
            m = re.match(rf"^\s*{label}\s*[:\-]?\s*(.*)$", line.text, re.I)
            if not m:
                continue
            inline = m.group(1).strip()
            if inline:
                return Found(value=inline, page=line.page, line=line.n, text=line.text)
            if i + 1 < len(lines) and lines[i + 1].page == line.page:
                nxt = lines[i + 1]
                return Found(value=nxt.text, page=nxt.page, line=nxt.n, text=nxt.text)
    return None


def find_letterhead(lines: Sequence[Line]) -> Found | None:
    """Fallback vendor: the first real line near the top that is not a document heading."""
    for line in lines[:6]:
        if re.search(r"[A-Za-z]{3,}", line.text) and not HEADING.match(line.text):
            return Found(value=line.text, page=line.page, line=line.n, text=line.text)
    return None


def find_total(lines: Sequence[Line]) -> Found | None:
    """The bottom line. Label groups are tried in priority order; within a group the last hit wins."""
    for pattern in TOTAL_PATTERNS:
        hits = [
            Found(value=m.group(1).strip(), page=line.page, line=line.n, text=line.text)
            for line in lines
            if (m := pattern.search(line.text))
        ]
        if hits:
            return hits[-1]
    return None
