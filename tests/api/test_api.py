from __future__ import annotations

from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from freight_invoice_reader.api.app import create_app
from freight_invoice_reader.config import Settings


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(create_app(Settings(max_files=3, max_upload_mb=1)))


def upload(client: TestClient, samples: dict[str, Path], *names: str):  # type: ignore[no-untyped-def]
    files = [("files", (f"{n}.pdf", samples[n].read_bytes(), "application/pdf")) for n in names]
    return client.post("/api/v1/extract", files=files)


def test_health(client: TestClient) -> None:
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["ocr_available"] is True
    assert body["version"]


def test_extract_returns_fields_lines_and_status(client: TestClient, samples: dict[str, Path]) -> None:
    r = upload(client, samples, "style_b", "mismatch")
    assert r.status_code == 200
    docs = r.json()["documents"]
    assert [d["status"] for d in docs] == ["ok", "review"]
    b = docs[0]
    assert b["total"] == 2185.0
    assert b["fields"]["invoice_number"]["value"] == "88213"
    assert b["lines"][0]["page"] == 1
    assert len(b["lines"]) >= 8
    f = b["fields"]["invoice_number"]
    assert next(x for x in b["lines"] if x["page"] == f["page"] and x["n"] == f["line"])["text"] == f["text"]


def test_a_bad_file_does_not_stop_the_others(client: TestClient, samples: dict[str, Path]) -> None:
    files = [
        ("files", ("good.pdf", samples["style_b"].read_bytes(), "application/pdf")),
        ("files", ("virus.pdf", b"MZ\x90\x00not a pdf", "application/pdf")),
    ]
    r = client.post("/api/v1/extract", files=files)
    assert r.status_code == 200
    body = r.json()
    assert len(body["documents"]) == 1
    assert body["errors"] == [{"filename": "virus.pdf", "detail": "Only PDF, PNG, JPG and TIFF files can be read."}]


def test_too_many_files(client: TestClient, samples: dict[str, Path]) -> None:
    r = upload(client, samples, "style_a", "style_b", "style_c", "dots")
    assert r.status_code == 413
    assert "at most 3" in r.json()["detail"]


def test_oversize_file_is_reported_per_file(samples: dict[str, Path]) -> None:
    c = TestClient(create_app(Settings(max_upload_mb=0)))
    r = c.post("/api/v1/extract", files=[("files", ("a.pdf", samples["style_a"].read_bytes(), "application/pdf"))])
    assert r.status_code == 200
    assert r.json()["documents"] == []
    assert "larger than 0 MB" in r.json()["errors"][0]["detail"]


def test_no_files(client: TestClient) -> None:
    assert client.post("/api/v1/extract").status_code == 422


def test_sample(client: TestClient) -> None:
    r = client.get("/api/v1/sample")
    assert r.status_code == 200
    d = r.json()["documents"][0]
    assert d["filename"] == "sample-invoice.pdf"
    assert d["status"] == "ok"
    assert d["total"] == 2185.0


def test_export_round_trip(client: TestClient, samples: dict[str, Path]) -> None:
    docs = upload(client, samples, "style_b", "mismatch").json()["documents"]
    r = client.post("/api/v1/export", json={"documents": docs})
    assert r.status_code == 200
    assert r.headers["content-disposition"] == 'attachment; filename="invoices.xlsx"'
    wb = load_workbook(BytesIO(r.content))
    assert wb["Invoices"].max_row == 3


def test_export_needs_documents(client: TestClient) -> None:
    assert client.post("/api/v1/export", json={"documents": []}).status_code == 422


def test_security_headers(client: TestClient) -> None:
    r = client.get("/")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]
    assert "default-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-request-id"]
    assert client.get("/api/v1/health").headers["cache-control"] == "no-store"


def test_request_id_is_passed_through(client: TestClient) -> None:
    assert client.get("/api/v1/health", headers={"x-request-id": "abc123"}).headers["x-request-id"] == "abc123"
