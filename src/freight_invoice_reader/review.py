"""Checks that need more than one document: rate confirmation match and duplicates.

A carrier invoice is compared with the rate confirmation for the same load, found by a shared
load, PRO, BOL or PO number. Duplicates are looked for by invoice number and by shared reference
plus amount, because the invoice number alone is not enough.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel, Field

from .models import Document
from .parse.document import TOLERANCE

REFERENCE_KEYS = ("load_number", "pro_number", "bol_number", "po_number")
# Charges that are usually extra to an agreed rate. Fuel is listed too, since a rate confirmation
# often says whether fuel is included.
EXTRA_CHARGE = re.compile(
    r"detention|detain|layover|lumper|unload|tonu|truck\s*order|extra\s*stop|stop[\s-]*off|reconsign|"
    r"liftgate|lift\s*gate|inside\s*delivery|redeliver|storage|demurrage|driver\s*assist|tarp|"
    r"pallet|scale|weigh|fuel",
    re.IGNORECASE,
)

MatchState = Literal["matched", "over", "under", "no_rate_confirmation", "rate_confirmation", "not_applicable"]


class Extra(BaseModel):
    description: str
    amount: float


class Review(BaseModel):
    """What the whole batch says about one document."""

    index: int
    state: MatchState = "not_applicable"
    reference: str | None = None
    # Index of the rate confirmation an invoice was matched to, or of the invoices a rate confirmation covers.
    matched_with: list[int] = Field(default_factory=list)
    agreed: float | None = None
    billed: float | None = None
    difference: float | None = None
    extras: list[Extra] = Field(default_factory=list)
    explained: float = 0.0
    duplicates: list[int] = Field(default_factory=list)
    # Things in this review that put the document in the review queue.
    problems: list[str] = Field(default_factory=list)
    status: Literal["ok", "review"] = "ok"


def norm(value: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", value.upper())


def references(doc: Document) -> dict[str, str]:
    """Normalised reference numbers on a document, mapped back to the value as printed."""
    out: dict[str, str] = {}
    for key in REFERENCE_KEYS:
        found = doc.fields.get(key)
        if found and len(n := norm(found.value)) >= 3:
            out.setdefault(n, found.value.strip())
    return out


def _money(n: float) -> str:
    return f"${abs(n):,.2f}"


def review_batch(docs: Sequence[Document]) -> list[Review]:
    reviews = [Review(index=i) for i in range(len(docs))]
    refs = [references(d) for d in docs]
    invoices = [i for i, d in enumerate(docs) if d.kind == "invoice"]
    rate_cons = [i for i, d in enumerate(docs) if d.kind == "rate confirmation"]

    for i in rate_cons:
        reviews[i].state = "rate_confirmation"
        reviews[i].agreed = docs[i].total

    _match_rate_confirmations(docs, reviews, refs, invoices, rate_cons)
    _find_duplicates(docs, reviews, refs, invoices)

    for r in reviews:
        d = docs[r.index]
        r.status = "review" if (d.warnings or r.problems) else "ok"
    return reviews


def _match_rate_confirmations(
    docs: Sequence[Document],
    reviews: list[Review],
    refs: list[dict[str, str]],
    invoices: list[int],
    rate_cons: list[int],
) -> None:
    for i in invoices:
        r = reviews[i]
        r.state = "no_rate_confirmation"
        r.billed = docs[i].total
        shared = [(rc, sorted(refs[i].keys() & refs[rc].keys())) for rc in rate_cons]
        shared = [(rc, keys) for rc, keys in shared if keys]
        if not shared:
            continue
        r.matched_with = [rc for rc, _ in shared]
        r.reference = refs[i][shared[0][1][0]]
        agreed = {reviews[rc].agreed for rc, _ in shared if reviews[rc].agreed is not None}
        for rc, _ in shared:
            reviews[rc].matched_with.append(i)
        if len(agreed) > 1:
            r.problems.append(
                f"Rate confirmations for {r.reference} disagree: "
                + ", ".join(sorted(_money(a) for a in agreed if a is not None))
                + "."
            )
            r.state = "no_rate_confirmation"
            continue
        r.agreed = next(iter(agreed)) if agreed else None
        if r.agreed is None or r.billed is None:
            r.state = "no_rate_confirmation"
            continue
        r.difference = round(r.billed - r.agreed, 2)
        if abs(r.difference) <= TOLERANCE:
            r.state = "matched"
            continue
        r.state = "over" if r.difference > 0 else "under"
        if r.difference > 0:
            # A charge the rate confirmation also lists, at the same amount, was agreed.
            covered = {round(it.amount, 2) for rc, _ in shared for it in docs[rc].items}
            r.extras = [
                Extra(description=it.description, amount=it.amount)
                for it in docs[i].items
                if EXTRA_CHARGE.search(it.description) and round(it.amount, 2) not in covered
            ]
            r.explained = round(sum(e.amount for e in r.extras), 2)
        gap = f"{_money(r.difference)} {r.state}"
        r.problems.append(f"Billed {_money(r.billed)}, which is {gap} the rate confirmation ({_money(r.agreed)}).")


def _find_duplicates(
    docs: Sequence[Document], reviews: list[Review], refs: list[dict[str, str]], invoices: list[int]
) -> None:
    def vendor(i: int) -> str:
        f = docs[i].fields.get("vendor")
        return norm(f.value) if f else ""

    def number(i: int) -> str:
        f = docs[i].fields.get("invoice_number")
        return norm(f.value) if f else ""

    for a_pos, a in enumerate(invoices):
        for b in invoices[a_pos + 1 :]:
            same_number = (
                bool(number(a))
                and number(a) == number(b)
                and (not vendor(a) or not vendor(b) or vendor(a) == vendor(b))
            )
            same_load_and_amount = (
                bool(refs[a].keys() & refs[b].keys()) and docs[a].total is not None and docs[a].total == docs[b].total
            )
            if not (same_number or same_load_and_amount):
                continue
            for x, y in ((a, b), (b, a)):
                reviews[x].duplicates.append(y)
                if same_number and docs[a].total != docs[b].total:
                    why = "has the same invoice number but a different total"
                elif same_number:
                    why = "has the same invoice number"
                else:
                    why = "has the same load reference and total"
                reviews[x].problems.append(f"Possible duplicate: {docs[y].filename} {why}.")
