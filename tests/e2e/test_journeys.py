"""What a broker does with the page: add a batch, find the problem, fix a value, export."""

from __future__ import annotations

import csv
import io
import re
from pathlib import Path

import pytest

pytest.importorskip("playwright")
from openpyxl import load_workbook
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.e2e


def add(page: Page, samples: dict[str, Path], *names: str) -> None:
    """Add files the way a person would, and wait until they have been read and checked."""
    before = page.locator("button.file").count()
    page.set_input_files("#picker", [str(samples[n]) for n in names])
    expect(page.locator("button.file")).to_have_count(before + len(names))
    expect(page.locator("#progress")).to_be_hidden()


def open_file(page: Page, name: str) -> None:
    page.locator("button.file", has_text=name).click()
    expect(page.locator("#ledger h2")).to_have_text(name)


def test_batch_summary_counts_the_problems(page: Page, samples: dict[str, Path]) -> None:
    add(page, samples, "ratecon", "over", "ratecon2", "exact", "style_b", "mismatch")
    tape = page.locator("#tape")
    expect(tape).to_contain_text("6")
    expect(tape).to_contain_text("2need review")
    expect(tape).to_contain_text("$150.00over the rate confirmation")
    expect(tape).to_contain_text("2invoices with no rate confirmation")
    assert "(2)" in page.title()


def test_overbilled_invoice_shows_the_charge_and_a_note(page: Page, samples: dict[str, Path]) -> None:
    add(page, samples, "ratecon", "over")
    open_file(page, "over.pdf")
    panel = page.locator(".panel.bad")
    expect(panel).to_contain_text("$150.00 over the rate confirmation")
    expect(panel).to_contain_text("Detention (2 hrs)")
    expect(panel).to_contain_text("account for the whole difference")
    page.get_by_role("button", name="Copy a note to the carrier").click()
    note = page.evaluate("() => navigator.clipboard.readText()")
    assert "SH-20531" in note
    assert "RL-884102" in note
    assert "Billed $1,832.50. The rate confirmation says $1,682.50. That is $150.00 over." in note
    assert "Detention (2 hrs) $150.00" in note
    expect(page.locator("#toast")).to_contain_text("Note copied.")


def test_matching_invoice_is_clean_and_links_to_its_rate_confirmation(page: Page, samples: dict[str, Path]) -> None:
    add(page, samples, "ratecon2", "exact")
    open_file(page, "exact.pdf")
    expect(page.locator(".panel.good")).to_contain_text("Matches the rate confirmation")
    page.locator(".panel .link", has_text="ratecon2.pdf").click()
    expect(page.locator("#ledger h2")).to_have_text("ratecon2.pdf")
    expect(page.locator("#ledger .panel")).to_contain_text("Invoiced on 1 invoice")


def test_invoice_without_rate_confirmation_says_so(page: Page, samples: dict[str, Path]) -> None:
    add(page, samples, "style_b")
    expect(page.locator("#ledger .panel")).to_contain_text("Not checked against a rate confirmation")
    expect(page.locator("#ledger .stamp-ok")).to_be_visible()


def test_adding_the_rate_confirmation_later_changes_the_answer(page: Page, samples: dict[str, Path]) -> None:
    add(page, samples, "over")
    expect(page.locator("#ledger .panel")).to_contain_text("Not checked")
    add(page, samples, "ratecon")
    open_file(page, "over.pdf")
    expect(page.locator(".panel.bad")).to_contain_text("$150.00 over")


def test_duplicate_is_flagged_on_both(page: Page, samples: dict[str, Path]) -> None:
    add(page, samples, "over", "over")
    expect(page.locator("#tape")).to_contain_text("2possible duplicates")
    expect(page.locator("#ledger .checks")).to_contain_text("Possible duplicate")
    expect(page.locator(".stamp-review")).to_have_count(2 + 1)  # two cards and the open one


def test_edit_a_value_and_the_checks_rerun(page: Page, samples: dict[str, Path]) -> None:
    add(page, samples, "mismatch")
    expect(page.locator("#ledger .checks")).to_contain_text("add up to 500.00 but the total reads 520.00")
    page.get_by_role("button", name="Edit Total").click()
    box = page.get_by_label("Total", exact=True)
    expect(box).to_be_focused()
    box.fill("$500.00")
    box.press("Enter")
    expect(page.locator("#ledger .stamp-ok")).to_be_visible()
    expect(page.locator("#ledger .row", has_text="Total")).to_contain_text("edited")
    expect(page.locator("#tape")).to_contain_text("0need review")


def test_edit_rejects_text_in_an_amount_and_escape_cancels(page: Page, samples: dict[str, Path]) -> None:
    add(page, samples, "mismatch")
    page.get_by_role("button", name="Edit Total").click()
    box = page.get_by_label("Total", exact=True)
    box.fill("lots")
    box.press("Enter")
    expect(page.get_by_role("alert").filter(has_text="Enter an amount")).to_be_visible()
    box.press("Escape")
    expect(page.locator(".row.editing")).to_have_count(0)
    expect(page.locator("#ledger .row", has_text="Total")).to_contain_text("$520.00")


def test_edit_a_charge_line(page: Page, samples: dict[str, Path]) -> None:
    add(page, samples, "mismatch")
    page.get_by_role("button", name="Edit Fuel surcharge").click()
    box = page.locator(".row.editing input")
    box.fill("70.00")
    box.press("Enter")
    expect(page.locator("#ledger .checks")).to_have_count(0)
    expect(page.locator("#ledger .stamp-ok")).to_be_visible()


def test_a_missing_field_can_be_entered_by_hand(page: Page, samples: dict[str, Path]) -> None:
    add(page, samples, "nodate")
    expect(page.locator("#ledger .checks")).to_contain_text("No invoice date found.")
    page.get_by_role("button", name="Enter Invoice date").click()
    box = page.get_by_label("Invoice date", exact=True)
    box.fill("2026-12-01")
    box.press("Enter")
    expect(page.locator("#ledger .stamp-ok")).to_be_visible()
    expect(page.locator("#ledger .row", has_text="Invoice date")).to_contain_text("2026-12-01")


def test_mark_as_checked_moves_it_out_of_the_queue(page: Page, samples: dict[str, Path]) -> None:
    add(page, samples, "mismatch", "style_b")
    open_file(page, "mismatch.pdf")
    page.get_by_role("button", name="Mark as checked").click()
    expect(page.locator("#ledger .stamp-checked")).to_be_visible()
    expect(page.locator("#tape")).to_contain_text("0need review")
    page.get_by_role("button", name="Checked by you").click()
    expect(page.locator("#ledger .stamp-review")).to_be_visible()


def test_filter_to_needs_review(page: Page, samples: dict[str, Path]) -> None:
    add(page, samples, "mismatch", "style_b", "exact")
    page.get_by_role("button", name=re.compile(r"^Needs review \d")).click()
    expect(page.locator("button.file")).to_have_count(1)
    expect(page.locator("#ledger h2")).to_have_text("mismatch.pdf")
    page.get_by_role("button", name=re.compile(r"^OK \d")).click()
    expect(page.locator("button.file")).to_have_count(2)
    page.get_by_role("button", name=re.compile(r"^All \d")).click()
    expect(page.locator("button.file")).to_have_count(3)


def test_remove_then_undo(page: Page, samples: dict[str, Path]) -> None:
    add(page, samples, "style_a", "style_b")
    page.get_by_role("button", name="Remove style_a.pdf").click()
    expect(page.locator("button.file")).to_have_count(1)
    expect(page.locator("#toast")).to_contain_text("Removed style_a.pdf.")
    page.get_by_role("button", name="Undo").click()
    expect(page.locator("button.file")).to_have_count(2)


def test_removing_everything_returns_to_the_start(page: Page, samples: dict[str, Path]) -> None:
    add(page, samples, "style_a")
    page.get_by_role("button", name="Remove style_a.pdf").click()
    expect(page.get_by_role("button", name="Read a sample invoice")).to_be_visible()
    expect(page.get_by_role("button", name="Download spreadsheet")).to_be_disabled()
    expect(page.locator("#tape")).to_be_hidden()


def test_j_and_k_move_between_files(page: Page, samples: dict[str, Path]) -> None:
    add(page, samples, "style_a", "style_b", "style_c")
    open_file(page, "style_a.pdf")
    page.keyboard.press("j")
    expect(page.locator("#ledger h2")).to_have_text("style_b.pdf")
    page.keyboard.press("j")
    expect(page.locator("#ledger h2")).to_have_text("style_c.pdf")
    page.keyboard.press("j")
    expect(page.locator("#ledger h2")).to_have_text("style_c.pdf")
    page.keyboard.press("k")
    expect(page.locator("#ledger h2")).to_have_text("style_b.pdf")


def test_typing_j_in_an_edit_box_does_not_change_file(page: Page, samples: dict[str, Path]) -> None:
    add(page, samples, "style_a", "style_b")
    open_file(page, "style_a.pdf")
    page.get_by_role("button", name="Edit Vendor").click()
    box = page.locator(".row.editing input")
    box.fill("Jjj")
    expect(page.locator("#ledger h2")).to_have_text("style_a.pdf")


def test_csv_download_has_the_match_columns(page: Page, samples: dict[str, Path], tmp_path: Path) -> None:
    add(page, samples, "ratecon", "over")
    with page.expect_download() as dl:
        page.get_by_role("button", name="Download CSV").click()
    assert dl.value.suggested_filename == "invoices.csv"
    path = tmp_path / "x.csv"
    dl.value.save_as(path)
    rows = list(csv.DictReader(io.StringIO(path.read_text(encoding="utf-8-sig"))))
    over = next(r for r in rows if r["File"] == "over.pdf")
    assert over["Rate confirmation total"] == "1682.5"
    assert over["Difference"] == "150.0"
    assert over["Match"] == "Over rate confirmation"
    assert over["Status"] == "Review"


def test_spreadsheet_carries_edits_and_checked(page: Page, samples: dict[str, Path], tmp_path: Path) -> None:
    add(page, samples, "mismatch")
    page.get_by_role("button", name="Edit Total").click()
    page.get_by_label("Total", exact=True).fill("$500.00")
    page.get_by_label("Total", exact=True).press("Enter")
    expect(page.locator("#ledger .stamp-ok")).to_be_visible()
    with page.expect_download() as dl:
        page.get_by_role("button", name="Download spreadsheet").click()
    path = tmp_path / "x.xlsx"
    dl.value.save_as(path)
    ws = load_workbook(path)["Invoices"]
    head = [c.value for c in ws[1]]
    row = dict(zip(head, [c.value for c in ws[2]], strict=True))
    assert row["Total"] == 500
    assert row["Status"] == "OK"
    assert "Edited by a person: Total" in row["Notes"]


def test_a_second_upload_keeps_the_first(page: Page, samples: dict[str, Path]) -> None:
    add(page, samples, "style_a")
    add(page, samples, "style_b")
    expect(page.locator("button.file")).to_have_count(2)


def test_two_bad_files_each_get_a_dismissable_message(page: Page, samples: dict[str, Path], tmp_path: Path) -> None:
    a, b = tmp_path / "a.txt", tmp_path / "b.docx"
    a.write_text("x")
    b.write_text("y")
    page.set_input_files("#picker", [str(a), str(b)])
    expect(page.locator(".file-error")).to_have_count(2)
    expect(page.locator(".file-error").first).to_contain_text("Only PDF, PNG, JPG and TIFF files can be read.")
    page.get_by_role("button", name="Dismiss message for a.txt").click()
    expect(page.locator(".file-error")).to_have_count(1)


def test_file_names_with_markup_are_shown_as_text(page: Page, tmp_path: Path, samples: dict[str, Path]) -> None:
    evil = tmp_path / "<img src=x onerror=alert(1)>.pdf"
    evil.write_bytes(samples["style_a"].read_bytes())
    page.set_input_files("#picker", str(evil))
    expect(page.locator("button.file")).to_have_count(1)
    assert page.locator("#files img").count() == 0
    expect(page.locator("#ledger h2")).to_contain_text("<img src=x onerror=alert(1)>.pdf")


def test_phone_width_has_no_sideways_scroll_with_everything_open(page: Page, samples: dict[str, Path]) -> None:
    add(page, samples, "ratecon", "over", "exact", "mismatch", "style_b")
    open_file(page, "over.pdf")
    page.set_viewport_size({"width": 360, "height": 800})
    assert page.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth") <= 0


def test_accessibility_scan_finds_nothing_serious(page: Page, samples: dict[str, Path]) -> None:
    from axe_playwright_python.sync_playwright import Axe

    add(page, samples, "ratecon", "over", "mismatch")
    open_file(page, "over.pdf")
    page.get_by_role("button", name="Edit Total").click()
    page.wait_for_timeout(1500)  # let the printout finish feeding in
    results = Axe().run(page)
    bad = [v for v in results.response["violations"] if v["impact"] in ("serious", "critical")]
    assert bad == [], [(v["id"], [n["target"] for n in v["nodes"]][:3]) for v in bad]


def test_invoice_without_any_reference_can_be_matched_once_a_load_number_is_entered(
    page: Page, samples: dict[str, Path]
) -> None:
    add(page, samples, "ratecon", "nodate")
    open_file(page, "nodate.pdf")
    expect(page.locator("#ledger .panel")).to_contain_text("cannot be matched")
    page.get_by_role("button", name="Enter the load number").click()
    box = page.get_by_label("Load or ref", exact=True)
    expect(box).to_be_focused()
    box.fill("RL-884102")
    box.press("Enter")
    expect(page.locator(".panel.bad")).to_contain_text("$982.50 under the rate confirmation")
    expect(page.locator("#ledger .row", has_text="Load or ref")).to_contain_text("edited")


def test_dropping_more_files_than_one_request_allows_still_reads_them_all(
    page: Page, samples: dict[str, Path], tmp_path: Path
) -> None:
    files = []
    for i in range(27):
        f = tmp_path / f"inv-{i:02}.pdf"
        f.write_bytes(samples["style_a"].read_bytes())
        files.append(str(f))
    page.set_input_files("#picker", files)
    expect(page.locator("button.file")).to_have_count(27, timeout=30000)
    expect(page.locator(".file-error")).to_have_count(0)
