"""Find charge lines: a description followed by an amount."""

from __future__ import annotations

import re
from collections.abc import Collection, Sequence

from ..models import Item, Line
from .money import parse_money
from .patterns import AMOUNT_AT_END, CURRENCY_TAIL, NOT_AN_ITEM, TRAILING_NUM, UNIT_TAIL


def find_items(lines: Sequence[Line], skip: Collection[tuple[int, int]] = ()) -> list[Item]:
    """Lines that end in an amount and start with a description.

    Quantity, rate and unit columns before the amount are dropped from the description, so
    "Detention 2 hrs @ 75.00 150.00" becomes "Detention" with an amount of 150.00.
    Lines listed in `skip` (page, line) were already used for another field.
    """
    items: list[Item] = []
    for line in lines:
        if (line.page, line.n) in skip:
            continue
        text = CURRENCY_TAIL.sub("", line.text)
        m = AMOUNT_AT_END.search(text)
        if not m:
            continue
        head = text[: m.start()].rstrip()
        for _ in range(3):
            head = UNIT_TAIL.sub("", TRAILING_NUM.sub("", head)).strip()
        head = head.strip(" .:-")
        if not re.search(r"[A-Za-z]{3,}", head) or NOT_AN_ITEM.search(head):
            continue
        amount = parse_money(m.group(1))
        if amount is None:
            continue
        items.append(Item(description=head, amount=amount, page=line.page, line=line.n, text=line.text))
    return items
