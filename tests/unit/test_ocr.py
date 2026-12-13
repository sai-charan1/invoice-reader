from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from freight_invoice_reader.errors import OcrUnavailable, UnreadableFile
from freight_invoice_reader.extract import ocr


def test_missing_tools_give_a_clear_error(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(ocr, "available", lambda: False)
    with pytest.raises(OcrUnavailable, match="Tesseract"):
        ocr.read_image(tmp_path / "x.png", timeout=5)
    with pytest.raises(OcrUnavailable):
        ocr.read_scanned_pdf(tmp_path / "x.pdf", dpi=100, max_pages=1, timeout=5)


def _raise(exc: Exception):
    def run(*_a: object, **_k: object) -> None:
        raise exc

    return run


def test_timeout_is_reported(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(ocr, "available", lambda: True)
    monkeypatch.setattr(subprocess, "run", _raise(subprocess.TimeoutExpired("tesseract", 1)))
    with pytest.raises(UnreadableFile, match="longer than"):
        ocr.read_image(tmp_path / "x.png", timeout=1)


def test_tesseract_failure_is_reported(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(ocr, "available", lambda: True)
    monkeypatch.setattr(subprocess, "run", _raise(subprocess.CalledProcessError(1, "tesseract")))
    with pytest.raises(UnreadableFile, match="as an image"):
        ocr.read_image(tmp_path / "x.png", timeout=1)


def test_pdftoppm_failure_is_reported(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(ocr, "available", lambda: True)
    monkeypatch.setattr(subprocess, "run", _raise(subprocess.CalledProcessError(1, "pdftoppm")))
    with pytest.raises(UnreadableFile, match="page images"):
        ocr.read_scanned_pdf(tmp_path / "x.pdf", dpi=100, max_pages=1, timeout=1)
