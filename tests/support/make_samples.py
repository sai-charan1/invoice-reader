"""Generate sample carrier invoices in several layouts. All names and numbers are invented."""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

from PIL import Image
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas


def _page(path: Path, rows: list[list[tuple[int, str]]], size: int = 10) -> None:
    c = canvas.Canvas(str(path), pagesize=letter)
    y = 740
    for row in rows:
        for x, text in row:
            c.setFont("Helvetica-Bold" if text.isupper() and len(text) < 20 else "Helvetica", size)
            c.drawString(x, y, text)
        y -= 16
    c.save()


def style_a(path: Path) -> None:
    """Label: value layout, charges as 'description  amount'."""
    _page(
        path,
        [
            [(50, "Summit Haul Transport Inc.")],
            [(50, "INVOICE")],
            [(50, "Invoice No: SH-20417")],
            [(50, "Invoice Date: 12/04/2026")],
            [(50, "Due Date: 01/03/2027")],
            [(50, "Terms: Net 30")],
            [(50, "Bill To: Arrow Freight Brokers")],
            [(50, "PRO # 7731904")],
            [(50, "BOL # BL-558201")],
            [(50, "Origin: Dallas, TX")],
            [(50, "Destination: Atlanta, GA")],
            [(50, "Linehaul"), (400, "1,450.00")],
            [(50, "Fuel surcharge"), (400, "232.50")],
            [(50, "Detention (2 hrs)"), (400, "150.00")],
            [(50, "Total Due"), (400, "$1,832.50")],
        ],
    )


def style_b(path: Path) -> None:
    """Table with quantity and rate columns, Remit To block, 'Balance Due'."""
    _page(
        path,
        [
            [(50, "INVOICE")],
            [(50, "Inv # 88213"), (300, "Invoice Date: Dec 4, 2026")],
            [(50, "Remit To:")],
            [(50, "Blue Ridge Freight LLC")],
            [(50, "Customer: Tenet Logistics")],
            [(50, "Load Number: 55-7712")],
            [(50, "Description"), (300, "Qty"), (360, "Rate"), (440, "Amount")],
            [(50, "Line haul"), (300, "1"), (360, "2,100.00"), (440, "2,100.00")],
            [(50, "Lumper fee"), (300, "1"), (360, "85.00"), (440, "85.00")],
            [(50, "Balance Due"), (440, "$2,185.00")],
        ],
    )


def style_c(path: Path) -> None:
    """Different wording: 'INVOICE: id', date without a colon, 'Pay To', 'Invoice Total'."""
    _page(
        path,
        [
            [(50, "Lone Star Carriers")],
            [(50, "INVOICE: BR-2231")],
            [(50, "Invoice Date 11/30/2026")],
            [(50, "Pay To: Lone Star Carriers")],
            [(50, "Shipment Ref: 99120-A")],
            [(50, "MC # 884412")],
            [(50, "Base rate"), (400, "$900.00")],
            [(50, "Stop-off charge"), (400, "$75.00")],
            [(50, "Invoice Total"), (400, "$975.00")],
        ],
    )


def style_mismatch(path: Path) -> None:
    """Charges add up to 500.00 but the total says 520.00."""
    _page(
        path,
        [
            [(50, "North Plains Trucking")],
            [(50, "Invoice Number: NP-1009")],
            [(50, "Invoice Date: 12/01/2026")],
            [(50, "Linehaul"), (400, "450.00")],
            [(50, "Fuel surcharge"), (400, "50.00")],
            [(50, "Total Due"), (400, "$520.00")],
        ],
    )


def _plain(path: Path, rows: list[str]) -> None:
    _page(path, [[(50, r)] for r in rows])


EXTRA = {
    "dots": [
        "Acme Trucking Co",
        "Invoice #: 5521",
        "Date: 12/2/2026",
        "Linehaul ........ 1,450.00",
        "Fuel Surcharge .... 232.50",
        "Total: 1,682.50",
    ],
    "credit": [
        "Mile High Express",
        "Invoice Number 7788",
        "Invoice Date: Dec. 4, 2026",
        "Linehaul 2,000.00 USD",
        "Detention 2 hrs @ 75.00 150.00",
        "Discount (100.00)",
        "Amount Due: $2,050.00 USD",
    ],
    "tax": [
        "Gulf Coast Carriers",
        "INV-0091",
        "Invoice Date: 2026-12-04",
        "Freight charge $800.00",
        "Sales tax 8.25% $66.00",
        "Total $866.00",
    ],
    "bare": ["Prairie Line", "Invoice 44102", "Date: 12/04/2026", "Linehaul $500.00", "TOTAL DUE $500.00"],
    "ratecon": [
        "Redline Logistics LLC",
        "RATE CONFIRMATION",
        "Load #: RL-884102",
        "Carrier: Summit Haul Transport Inc.",
        "MC # 553210",
        "Origin: Dallas, TX",
        "Destination: Atlanta, GA",
        "Linehaul $1,450.00",
        "Fuel $232.50",
        "Total Carrier Pay: $1,682.50",
    ],
    "nodate": ["Delta Haul Co", "Invoice Number 3302", "Linehaul $700.00", "Total Due $700.00"],
    # An invoice for the load on "ratecon" that bills detention the rate confirmation does not have.
    "over": [
        "Summit Haul Transport Inc.",
        "INVOICE",
        "Invoice No: SH-20531",
        "Invoice Date: 12/05/2026",
        "Due Date: 01/04/2027",
        "Load #: RL-884102",
        "Linehaul $1,450.00",
        "Fuel surcharge $232.50",
        "Detention (2 hrs) $150.00",
        "Total Due $1,832.50",
    ],
    # A second rate confirmation, and an invoice that bills exactly what it agreed.
    "ratecon2": [
        "Redline Logistics LLC",
        "RATE CONFIRMATION",
        "Load #: RL-770031",
        "Carrier: Lone Star Carriers",
        "Linehaul $900.00",
        "Total Carrier Pay: $900.00",
    ],
    "exact": [
        "Lone Star Carriers",
        "INVOICE",
        "Invoice No: LS-4410",
        "Invoice Date: 12/06/2026",
        "Load #: RL-770031",
        "Linehaul $900.00",
        "Total Due $900.00",
    ],
}


def scan_of(src: Path, dst: Path) -> None:
    """Turn a PDF into an image-only PDF, as if it had been scanned."""
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["pdftoppm", "-r", "200", "-png", str(src), f"{tmp}/p"], check=True)
        img = Image.open(sorted(Path(tmp).glob("p*.png"))[0]).convert("L")
        img.save(dst, "PDF", resolution=200)


def make_all(folder: Path) -> dict[str, Path]:
    folder.mkdir(parents=True, exist_ok=True)
    out = {n: folder / f"{n}.pdf" for n in ("style_a", "style_b", "style_c", "mismatch", "scan_a")}
    style_a(out["style_a"])
    style_b(out["style_b"])
    style_c(out["style_c"])
    style_mismatch(out["mismatch"])
    scan_of(out["style_a"], out["scan_a"])
    for name, rows in EXTRA.items():
        out[name] = folder / f"{name}.pdf"
        _plain(out[name], rows)
    return out


if __name__ == "__main__":
    make_all(Path(__file__).resolve().parents[2] / "samples")
