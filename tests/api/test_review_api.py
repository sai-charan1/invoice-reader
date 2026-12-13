from __future__ import annotations

import csv
import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from freight_invoice_reader.api.app import create_app
from freight_invoice_reader.config import Settings


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(create_app(Settings(max_files=3, max_upload_mb=1)))


def read(client: TestClient, samples: dict[str, Path], *names: str) -> list[dict]:  # type: ignore[type-arg]
    files = [("files", (f"{n}.pdf", samples[n].read_bytes(), "application/pdf")) for n in names]
    r = client.post("/api/v1/extract", files=files)
    assert r.status_code == 200
    return r.json()["documents"]  # type: ignore[no-any-return]


def test_review_matches_and_flags(client: TestClient, samples: dict[str, Path]) -> None:
    docs = read(client, samples, "ratecon", "over", "exact")
    r = client.post("/api/v1/review", json={"documents": docs})
    assert r.status_code == 200
    reviews = r.json()["reviews"]
    assert [x["state"] for x in reviews] == ["rate_confirmation", "over", "no_rate_confirmation"]
    assert reviews[1]["difference"] == 150.0
    assert reviews[1]["status"] == "review"


def test_review_recomputes_after_an_edit(client: TestClient, samples: dict[str, Path]) -> None:
    docs = read(client, samples, "mismatch")
    assert docs[0]["status"] == "review"
    docs[0]["fields"]["total"]["value"] = "$500.00"
    out = client.post("/api/v1/review", json={"documents": docs}).json()
    assert out["documents"][0]["status"] == "ok"
    assert out["reviews"][0]["status"] == "ok"


def test_review_is_stable_when_repeated(client: TestClient, samples: dict[str, Path]) -> None:
    docs = read(client, samples, "scan_a", "mismatch")
    once = client.post("/api/v1/review", json={"documents": docs}).json()
    twice = client.post("/api/v1/review", json={"documents": once["documents"]}).json()
    assert once == twice


@pytest.mark.parametrize("body", [{}, {"documents": []}, {"documents": "x"}, {"documents": [{"nope": 1}]}, []])
def test_review_rejects_bad_payloads(client: TestClient, body: object) -> None:
    assert client.post("/api/v1/review", json=body).status_code == 422


def test_review_rejects_more_than_200_documents(client: TestClient) -> None:
    doc = {"filename": "a.pdf"}
    assert client.post("/api/v1/review", json={"documents": [doc] * 201}).status_code == 422
    assert client.post("/api/v1/review", json={"documents": [doc] * 200}).status_code == 200


def test_csv_export_columns_and_status(client: TestClient, samples: dict[str, Path]) -> None:
    docs = read(client, samples, "ratecon", "over")
    r = client.post("/api/v1/export?format=csv", json={"documents": docs})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    assert 'filename="invoices.csv"' in r.headers["content-disposition"]
    assert r.content.startswith(b"\xef\xbb\xbf")  # Excel opens UTF-8 CSV correctly with a BOM
    rows = list(csv.DictReader(io.StringIO(r.content.decode("utf-8-sig"))))
    assert [x["Match"] for x in rows] == ["Rate confirmation", "Over rate confirmation"]
    assert rows[1]["Difference"] == "150.0"


def test_csv_export_neutralises_formulas(client: TestClient, samples: dict[str, Path]) -> None:
    docs = read(client, samples, "style_a")
    docs[0]["filename"] = '=HYPERLINK("http://x")'
    docs[0]["fields"]["vendor"]["value"] = "@SUM(A1)"
    text = client.post("/api/v1/export?format=csv", json={"documents": docs}).content.decode("utf-8-sig")
    row = next(csv.DictReader(io.StringIO(text)))
    assert row["File"].startswith("'=")
    assert row["Vendor"].startswith("'@")


def test_csv_commas_quotes_and_newlines_survive(client: TestClient, samples: dict[str, Path]) -> None:
    docs = read(client, samples, "style_a")
    docs[0]["fields"]["vendor"]["value"] = 'Smith, "Big" Haul\nInc'
    text = client.post("/api/v1/export?format=csv", json={"documents": docs}).content.decode("utf-8-sig")
    assert next(csv.DictReader(io.StringIO(text)))["Vendor"] == 'Smith, "Big" Haul\nInc'


def test_unknown_export_format_is_rejected(client: TestClient, samples: dict[str, Path]) -> None:
    docs = read(client, samples, "style_a")
    assert client.post("/api/v1/export?format=exe", json={"documents": docs}).status_code == 422


def test_export_includes_checked_and_edits(client: TestClient, samples: dict[str, Path]) -> None:
    docs = read(client, samples, "mismatch")
    docs[0]["checked"] = True
    docs[0]["fields"]["total"]["value"] = "$500.00"
    docs[0]["fields"]["total"]["edited"] = True
    text = client.post("/api/v1/export?format=csv", json={"documents": docs}).content.decode("utf-8-sig")
    row = next(csv.DictReader(io.StringIO(text)))
    assert row["Checked by a person"] == "Yes"
    assert "Edited by a person: Total" in row["Notes"]


def test_garbage_and_truncated_files_never_crash_the_server(client: TestClient, samples: dict[str, Path]) -> None:
    good = samples["style_a"].read_bytes()
    cases = {
        "empty.pdf": b"",
        "junk.pdf": b"\x00" * 500,
        "cut.pdf": good[: len(good) // 2],
        "header.pdf": b"%PDF-1.7\n",
        "fake.png": b"\x89PNG\r\n\x1a\n" + b"x" * 40,
    }
    r = client.post(
        "/api/v1/extract", files=[("files", (n, b, "application/octet-stream")) for n, b in list(cases.items())[:3]]
    )
    assert r.status_code == 200
    assert len(r.json()["errors"]) == 3
    r = client.post(
        "/api/v1/extract", files=[("files", (n, b, "application/octet-stream")) for n, b in list(cases.items())[3:]]
    )
    assert r.status_code == 200
    assert len(r.json()["errors"]) == 2


def test_too_many_files_message_is_plain(client: TestClient, samples: dict[str, Path]) -> None:
    files = [("files", (f"{i}.pdf", samples["style_a"].read_bytes(), "application/pdf")) for i in range(4)]
    r = client.post("/api/v1/extract", files=files)
    assert r.status_code == 413
    assert r.json()["detail"] == "Send at most 3 files at a time."


def test_response_headers_are_set_on_every_route(client: TestClient) -> None:
    for path in ("/", "/api/v1/health", "/assets/app.js"):
        h = client.get(path).headers
        assert h["x-content-type-options"] == "nosniff"
        assert "script-src 'self'" in h["content-security-policy"]
        assert h["x-request-id"]


def test_html_has_no_inline_script_or_style(client: TestClient) -> None:
    html = client.get("/").text
    assert "<style" not in html
    assert " style=" not in html
    assert "onclick" not in html
    import re

    assert not re.findall(r"<script(?![^>]*\bsrc=)[^>]*>", html)
