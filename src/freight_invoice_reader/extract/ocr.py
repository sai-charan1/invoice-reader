"""Read scans with Tesseract. Both tools are external programs, so they are checked before use."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

from ..errors import OcrUnavailable, UnreadableFile
from ..models import Line


def available() -> bool:
    return shutil.which("tesseract") is not None and shutil.which("pdftoppm") is not None


def _require() -> None:
    if not available():
        raise OcrUnavailable("This file is a scan and needs OCR, but Tesseract and Poppler are not installed.")


def _image_lines(image: Path, page: int, timeout: int) -> list[Line]:
    try:
        out = subprocess.run(
            ["tesseract", str(image), "stdout", "--psm", "6"],
            capture_output=True,
            text=True,
            check=True,
            timeout=timeout,
        ).stdout
    except subprocess.TimeoutExpired as e:
        raise UnreadableFile(f"Reading page {page} took longer than {timeout} seconds.") from e
    except subprocess.CalledProcessError as e:
        raise UnreadableFile(f"Could not read page {page} as an image.") from e
    texts = (t.strip() for t in out.splitlines())
    return [Line(page=page, n=n, text=t) for n, t in enumerate((t for t in texts if t), 1)]


def read_image(path: Path, *, timeout: int) -> list[Line]:
    _require()
    return _image_lines(path, 1, timeout)


def read_scanned_pdf(path: Path, *, dpi: int, max_pages: int, timeout: int) -> list[Line]:
    _require()
    lines: list[Line] = []
    with tempfile.TemporaryDirectory() as tmp:
        try:
            subprocess.run(
                ["pdftoppm", "-r", str(dpi), "-l", str(max_pages), "-png", str(path), f"{tmp}/pg"],
                check=True,
                capture_output=True,
                timeout=timeout * max_pages,
            )
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
            raise UnreadableFile("Could not turn the PDF into page images.") from e
        for page, img in enumerate(sorted(Path(tmp).glob("pg*.png")), 1):
            lines += _image_lines(img, page, timeout)
    return lines
