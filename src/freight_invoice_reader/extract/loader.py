"""Pick the right reader for a file and say how it was read."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from ..config import Settings
from ..errors import UnsupportedFile
from ..models import Line, ReadMethod
from . import ocr
from .pdftext import read_text_pdf

FileType = Literal["pdf", "image"]

# A PDF with fewer characters than this has no usable text layer and is treated as a scan.
MIN_TEXT_CHARS = 40

_IMAGE_MAGIC = (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff", b"II*\x00", b"MM\x00*")


def detect_type(head: bytes) -> FileType:
    """Decide from the first bytes, not the file name, so a renamed file cannot slip through."""
    if head.startswith(b"%PDF-"):
        return "pdf"
    if head.startswith(_IMAGE_MAGIC):
        return "image"
    raise UnsupportedFile("Only PDF, PNG, JPG and TIFF files can be read.")


def read_lines(path: Path, settings: Settings) -> tuple[list[Line], ReadMethod]:
    with path.open("rb") as f:
        kind = detect_type(f.read(16))
    if kind == "image":
        return ocr.read_image(path, timeout=settings.ocr_timeout_s), "ocr"

    lines = read_text_pdf(path, max_pages=settings.max_pages)
    if sum(len(line.text) for line in lines) >= MIN_TEXT_CHARS:
        return lines, "text"
    return ocr.read_scanned_pdf(
        path, dpi=settings.ocr_dpi, max_pages=settings.max_pages, timeout=settings.ocr_timeout_s
    ), "ocr"
