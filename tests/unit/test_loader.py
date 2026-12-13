from __future__ import annotations

from pathlib import Path

import pytest

from freight_invoice_reader import read_bytes
from freight_invoice_reader.config import Settings
from freight_invoice_reader.errors import FileTooLarge, UnreadableFile, UnsupportedFile
from freight_invoice_reader.extract import detect_type


def test_type_is_decided_by_content_not_name() -> None:
    assert detect_type(b"%PDF-1.7 ...") == "pdf"
    assert detect_type(b"\x89PNG\r\n\x1a\n....") == "image"
    assert detect_type(b"\xff\xd8\xff\xe0....") == "image"
    with pytest.raises(UnsupportedFile):
        detect_type(b"MZ\x90\x00 this is a program")


def test_renamed_program_is_rejected() -> None:
    with pytest.raises(UnsupportedFile):
        read_bytes(b"MZ\x90\x00 not a pdf", "invoice.pdf")


def test_oversize_file_is_rejected(samples: dict[str, Path]) -> None:
    data = samples["style_a"].read_bytes()
    with pytest.raises(FileTooLarge):
        read_bytes(data, "big.pdf", Settings(max_upload_mb=0))


def test_damaged_pdf_gives_a_readable_error() -> None:
    with pytest.raises(UnreadableFile):
        read_bytes(b"%PDF-1.4\nthis is not really a pdf", "broken.pdf")


def test_upload_name_is_not_used_on_disk(samples: dict[str, Path]) -> None:
    doc = read_bytes(samples["style_a"].read_bytes(), "../../etc/passwd.pdf")
    assert doc.filename == "passwd.pdf"


def test_page_limit(samples: dict[str, Path]) -> None:
    doc = read_bytes(samples["style_a"].read_bytes(), "a.pdf", Settings(max_pages=1))
    assert {line.page for line in doc.lines} == {1}
