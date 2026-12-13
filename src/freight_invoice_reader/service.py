"""Read one file into a Document. Files are held in a temporary folder and deleted straight away."""

from __future__ import annotations

import logging
import tempfile
from pathlib import Path

from .config import Settings, get_settings
from .errors import FileTooLarge
from .extract import read_lines
from .models import Document
from .parse import parse_lines

log = logging.getLogger(__name__)


def read_path(path: str | Path, settings: Settings | None = None) -> Document:
    settings = settings or get_settings()
    path = Path(path)
    if path.stat().st_size > settings.max_upload_bytes:
        raise FileTooLarge(f"{path.name} is larger than {settings.max_upload_mb} MB.")
    lines, method = read_lines(path, settings)
    doc = parse_lines(lines, path.name, method)
    log.info("read file", extra={"read_name": path.name, "method": method, "status": doc.status})
    return doc


def read_bytes(data: bytes, filename: str, settings: Settings | None = None) -> Document:
    """Read an uploaded file. Nothing is kept after this returns."""
    settings = settings or get_settings()
    if len(data) > settings.max_upload_bytes:
        raise FileTooLarge(f"{filename} is larger than {settings.max_upload_mb} MB.")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "upload"  # never use the uploaded name on disk
        path.write_bytes(data)
        lines, method = read_lines(path, settings)
    doc = parse_lines(lines, Path(filename).name, method)
    log.info("read upload", extra={"read_name": doc.filename, "method": method, "status": doc.status})
    return doc
