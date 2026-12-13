from __future__ import annotations

from pathlib import Path

import pytest

from freight_invoice_reader import Document, read_path


def val(doc: Document, key: str) -> str | None:
    return doc.fields[key].value if key in doc.fields else None


def test_label_value_layout(samples: dict[str, Path]) -> None:
    d = read_path(samples["style_a"])
    assert d.method == "text"
    assert d.kind == "invoice"
    assert val(d, "invoice_number") == "SH-20417"
    assert val(d, "invoice_date") == "2026-12-04"
    assert val(d, "due_date") == "2027-01-03"
    assert (val(d, "terms") or "").lower() == "net 30"
    assert val(d, "pro_number") == "7731904"
    assert val(d, "bol_number") == "BL-558201"
    assert val(d, "vendor") == "Summit Haul Transport Inc."
    assert val(d, "bill_to") == "Arrow Freight Brokers"
    assert d.total == 1832.50
    assert [(i.description, i.amount) for i in d.items] == [
        ("Linehaul", 1450.00),
        ("Fuel surcharge", 232.50),
        ("Detention (2 hrs)", 150.00),
    ]
    # No "Remit To" block, so the vendor comes from the top line. That is a note, not a review flag.
    assert d.warnings == []
    assert d.notes == ["Vendor name taken from the top line of the page."]
    assert d.status == "ok"


def test_table_with_quantity_and_rate_columns(samples: dict[str, Path]) -> None:
    d = read_path(samples["style_b"])
    assert val(d, "invoice_number") == "88213"
    assert val(d, "invoice_date") == "2026-12-04"
    assert val(d, "vendor") == "Blue Ridge Freight LLC"
    assert val(d, "bill_to") == "Tenet Logistics"
    assert val(d, "load_number") == "55-7712"
    assert d.total == 2185.00
    assert [(i.description, i.amount) for i in d.items] == [("Line haul", 2100.00), ("Lumper fee", 85.00)]
    assert d.warnings == []
    assert d.notes == []


def test_different_wording(samples: dict[str, Path]) -> None:
    d = read_path(samples["style_c"])
    assert val(d, "invoice_number") == "BR-2231"
    assert val(d, "invoice_date") == "2026-11-30"
    assert val(d, "load_number") == "99120-A"
    assert val(d, "carrier_mc") == "884412"
    assert d.total == 975.00
    assert d.items_sum == 975.00


def test_every_value_points_to_its_source_line(samples: dict[str, Path]) -> None:
    d = read_path(samples["style_a"])
    lines = {(line.page, line.n): line.text for line in d.lines}
    for key, found in d.fields.items():
        assert lines[(found.page, found.line)] == found.text, key
    for item in d.items:
        assert lines[(item.page, item.line)] == item.text
    assert "SH-20417" in d.fields["invoice_number"].text
    assert "1,832.50" in d.fields["total"].text


def test_mismatch_is_flagged_not_hidden(samples: dict[str, Path]) -> None:
    d = read_path(samples["mismatch"])
    assert d.total == 520.00
    assert d.items_sum == 500.00
    assert any("add up to 500.00" in w for w in d.warnings)
    assert d.status == "review"


def test_scanned_invoice_is_read_with_ocr_and_flagged(samples: dict[str, Path]) -> None:
    d = read_path(samples["scan_a"])
    assert d.method == "ocr"
    assert val(d, "invoice_number") == "SH-20417"
    assert d.total == 1832.50
    assert any("OCR" in w for w in d.warnings)


def test_missing_fields_are_reported(tmp_path: Path) -> None:
    from reportlab.pdfgen import canvas

    p = tmp_path / "blank.pdf"
    c = canvas.Canvas(str(p))
    c.drawString(50, 750, "Thank you for your business. Please call us with any questions about this shipment.")
    c.save()
    d = read_path(p)
    assert "No invoice number found." in d.warnings
    assert "No total found." in d.warnings


def test_dot_leaders_and_bare_date_label(samples: dict[str, Path]) -> None:
    d = read_path(samples["dots"])
    assert val(d, "invoice_number") == "5521"
    assert val(d, "invoice_date") == "2026-12-02"
    assert d.total == 1682.50
    assert d.items_sum == 1682.50
    assert d.warnings == []


def test_credits_currency_codes_and_rate_text(samples: dict[str, Path]) -> None:
    d = read_path(samples["credit"])
    assert val(d, "invoice_date") == "2026-12-04"
    assert [(i.description, i.amount) for i in d.items] == [
        ("Linehaul", 2000.0),
        ("Detention", 150.0),
        ("Discount", -100.0),
    ]
    assert d.total == 2050.00
    assert d.warnings == []


def test_tax_line_and_bare_invoice_number(samples: dict[str, Path]) -> None:
    d = read_path(samples["tax"])
    assert val(d, "invoice_number") == "INV-0091"
    assert d.total == 866.00
    assert d.warnings == []
    assert val(read_path(samples["bare"]), "invoice_number") == "44102"


def test_rate_confirmation(samples: dict[str, Path]) -> None:
    d = read_path(samples["ratecon"])
    assert d.kind == "rate confirmation"
    assert val(d, "load_number") == "RL-884102"
    assert val(d, "origin") == "Dallas, TX"
    assert val(d, "carrier_mc") == "553210"
    assert d.total == 1682.50
    assert "invoice" not in " ".join(d.warnings).lower()


@pytest.mark.parametrize("name", ["style_a", "style_b", "style_c", "dots", "credit", "tax", "bare", "ratecon"])
def test_reading_is_repeatable(samples: dict[str, Path], name: str) -> None:
    assert read_path(samples[name]) == read_path(samples[name])
