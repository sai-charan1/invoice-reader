"""Browser tests. Run with `pytest -m e2e` after `playwright install chromium`."""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("playwright")
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.e2e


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
    page.locator(".row", has_text="Total").first.locator(".pick").focus()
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
