from __future__ import annotations

from pathlib import Path

import pytest
from openpyxl import load_workbook

from freight_invoice_reader import __version__
from freight_invoice_reader.cli import collect, main


def test_read_folder_writes_spreadsheet(
    samples: dict[str, Path], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "out.xlsx"
    code = main(["read", str(samples["style_a"].parent), "-o", str(out)])
    assert code == 0
    assert "flagged for review" in capsys.readouterr().out
    assert "Invoices" in load_workbook(out).sheetnames


def test_nothing_to_read_is_an_error(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["read", str(tmp_path / "missing")]) == 1
    err = capsys.readouterr().err
    assert "Not found" in err
    assert "No files to read" in err


def test_unreadable_file_is_reported_not_fatal(
    samples: dict[str, Path], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    bad = tmp_path / "bad.pdf"
    bad.write_bytes(b"not a pdf")
    out = tmp_path / "out.xlsx"
    code = main(["read", str(bad), str(samples["style_a"]), "-o", str(out)])
    assert code == 0
    assert "Could not read" in capsys.readouterr().err


def test_all_files_unreadable_exits_nonzero(tmp_path: Path) -> None:
    bad = tmp_path / "bad.pdf"
    bad.write_bytes(b"nope")
    assert main(["read", str(bad), "-o", str(tmp_path / "o.xlsx")]) == 1


def test_version_flag(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as e:
        main(["--version"])
    assert e.value.code == 0
    assert __version__ in capsys.readouterr().out


def test_collect_skips_other_file_types(tmp_path: Path) -> None:
    (tmp_path / "a.pdf").write_bytes(b"x")
    (tmp_path / "b.txt").write_text("x")
    assert [p.name for p in collect([str(tmp_path)])] == ["a.pdf"]
