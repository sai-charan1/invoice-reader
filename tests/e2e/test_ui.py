"""Browser tests. Run with `pytest -m e2e` after `playwright install chromium`."""

from __future__ import annotations

import socket
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
import uvicorn

pytest.importorskip("playwright")
from playwright.sync_api import Page, expect, sync_playwright

from freight_invoice_reader.api.app import create_app

pytestmark = pytest.mark.e2e
OUT = Path(__file__).parent / "out"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.fixture(scope="module")
def base_url() -> Iterator[str]:
    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(create_app(), host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=5)


@pytest.fixture
def page(base_url: str) -> Iterator[Page]:
    OUT.mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        pg = browser.new_page(viewport={"width": 1440, "height": 900})
        errors: list[str] = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        pg.goto(base_url)
        yield pg
        pg.screenshot(path=str(OUT / "last.png"))
        browser.close()
        assert errors == []


def test_empty_state_offers_sample(page: Page) -> None:
    expect(page.get_by_role("button", name="Read a sample invoice")).to_be_visible()
    expect(page.get_by_role("button", name="Download spreadsheet")).to_be_disabled()


def test_sample_is_read_and_ok(page: Page) -> None:
    page.get_by_role("button", name="Read a sample invoice").click()
    expect(page.locator("#ledger h2")).to_have_text("sample-invoice.pdf")
    expect(page.locator("#ledger .stamp-ok")).to_be_visible()
    expect(page.locator("#ledger")).to_contain_text("88213")
    expect(page.get_by_role("button", name="Download spreadsheet")).to_be_enabled()


def test_hover_lights_the_source_line(page: Page) -> None:
    page.get_by_role("button", name="Read a sample invoice").click()
    row = page.locator(".row", has_text="Invoice number")
    row.hover()
    lit = page.locator(".line.is-lit")
    expect(lit).to_have_count(1)
    expect(lit).to_contain_text("88213")
    assert page.locator("#trace path").count() == 1


def test_keyboard_focus_lights_the_source_line(page: Page) -> None:
    page.get_by_role("button", name="Read a sample invoice").click()
    page.locator(".row", has_text="Total").first.focus()
    expect(page.locator(".line.is-lit")).to_contain_text("2,185.00")


def test_wrong_file_type_is_explained(page: Page, tmp_path: Path) -> None:
    bad = tmp_path / "notes.txt"
    bad.write_text("not an invoice")
    page.set_input_files("#picker", str(bad))
    expect(page.locator(".file-error")).to_contain_text("Only PDF, PNG, JPG and TIFF")


def test_spreadsheet_downloads(page: Page) -> None:
    page.get_by_role("button", name="Read a sample invoice").click()
    with page.expect_download() as dl:
        page.get_by_role("button", name="Download spreadsheet").click()
    assert dl.value.suggested_filename == "invoices.xlsx"


def test_narrow_screen_stacks_without_sideways_scroll(page: Page) -> None:
    page.set_viewport_size({"width": 390, "height": 844})
    page.get_by_role("button", name="Read a sample invoice").click()
    expect(page.locator("#ledger")).to_be_visible()
    overflow = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
    assert overflow <= 0


def test_keyboard_focus_ring_is_visible(page: Page) -> None:
    page.get_by_role("button", name="Read a sample invoice").click()
    page.locator("button.file").first.focus()
    for _ in range(10):
        page.keyboard.press("Tab")
        if page.evaluate("() => document.activeElement.classList.contains('row')"):
            break
    ring = page.evaluate(
        "() => { const s = getComputedStyle(document.activeElement); return [s.outlineStyle, s.boxShadow]; }"
    )
    assert ring[0] != "none"
    assert ring[1] != "none"
