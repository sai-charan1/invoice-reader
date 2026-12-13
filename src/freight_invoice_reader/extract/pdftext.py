"""Read the text layer of a PDF."""

from __future__ import annotations

from pathlib import Path

import pdfplumber
from pdfminer.pdfparser import PDFSyntaxError
from pdfplumber.utils.exceptions import PdfminerException

from ..errors import UnreadableFile
from ..models import Line


def read_text_pdf(path: Path, *, max_pages: int) -> list[Line]:
    lines: list[Line] = []
    try:
        with pdfplumber.open(path) as pdf:
            for page_no, page in enumerate(pdf.pages[:max_pages], 1):
                text = page.extract_text() or ""
                texts = (t.strip() for t in text.splitlines())
                lines += [Line(page=page_no, n=n, text=t) for n, t in enumerate((t for t in texts if t), 1)]
    except (PdfminerException, PDFSyntaxError, ValueError, OSError) as e:
        raise UnreadableFile("This PDF could not be opened. It may be damaged or password protected.") from e
    return lines
