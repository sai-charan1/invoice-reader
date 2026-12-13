"""Data model shared by the parser, the spreadsheet writer and the HTTP API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, computed_field

DocumentKind = Literal["invoice", "rate confirmation"]
ReadMethod = Literal["text", "ocr"]


class Line(BaseModel):
    """One line of text on a page. `n` counts lines from 1 on that page."""

    page: int
    n: int
    text: str


class Found(BaseModel):
    """A value and the exact place it was read from."""

    value: str
    page: int
    line: int
    text: str
    # True when a person changed the value after it was read.
    edited: bool = False


class Item(BaseModel):
    """A charge line, such as linehaul or fuel surcharge."""

    description: str
    amount: float
    page: int
    line: int
    text: str
    edited: bool = False


class Document(BaseModel):
    """Everything read from one file."""

    filename: str
    kind: DocumentKind = "invoice"
    method: ReadMethod = "text"
    lines: list[Line] = Field(default_factory=list)
    fields: dict[str, Found] = Field(default_factory=dict)
    items: list[Item] = Field(default_factory=list)
    # Things that can change a number. Any warning marks the document as needing review.
    warnings: list[str] = Field(default_factory=list)
    # Plain information that does not mark the document.
    notes: list[str] = Field(default_factory=list)
    # Set by a person who has looked at the document and accepts it as it stands.
    checked: bool = False

    @computed_field  # type: ignore[prop-decorator]
    @property
    def total(self) -> float | None:
        from .parse.money import parse_money

        found = self.fields.get("total")
        return parse_money(found.value) if found else None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def items_sum(self) -> float:
        return round(sum(i.amount for i in self.items), 2)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def status(self) -> Literal["ok", "review"]:
        return "review" if self.warnings else "ok"
