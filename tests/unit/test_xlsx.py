from __future__ import annotations

from io import BytesIO
from pathlib import Path

from openpyxl import load_workbook

from freight_invoice_reader import read_path
from freight_invoice_reader.export.xlsx import safe, workbook_bytes
from freight_invoice_reader.models import Document, Found


def test_three_sheets_and_status(samples: dict[str, Path]) -> None:
    docs = [read_path(samples["style_b"]), read_path(samples["mismatch"])]
    wb = load_workbook(BytesIO(workbook_bytes(docs)))
    assert wb.sheetnames == ["Invoices", "Charge lines", "Where each value came from"]
    rows = list(wb["Invoices"].iter_rows(min_row=2, values_only=True))
    assert rows[0][0] == "style_b.pdf"
    cols = [c.value for c in wb["Invoices"][1]]
    status = cols.index("Status")
    assert rows[0][status] == "OK"
    assert rows[1][status] == "Review"
    src = [
        r
        for r in wb["Where each value came from"].iter_rows(min_row=2, values_only=True)
        if r[0] == "style_b.pdf" and r[1] == "Invoice #"
    ]
    assert src
    assert "88213" in src[0][4]


def test_text_from_a_document_is_never_a_formula() -> None:
    assert safe('=HYPERLINK("http://x")') == '\'=HYPERLINK("http://x")'
    assert safe("+1+1") == "'+1+1"
    assert safe("@SUM(A1)") == "'@SUM(A1)"
    assert safe("Summit Haul") == "Summit Haul"
    assert safe(12.5) == 12.5
    doc = Document(
        filename="=evil.pdf",
        fields={"vendor": Found(value="=cmd|' /C calc'!A0", page=1, line=1, text="=cmd|' /C calc'!A0")},
    )
    ws = load_workbook(BytesIO(workbook_bytes([doc])))["Invoices"]
    cells = [c.value for c in ws[2] if isinstance(c.value, str)]
    assert not any(v.startswith("=") for v in cells)
