"""Errors a caller can show to a person."""

from __future__ import annotations


class ReaderError(Exception):
    """Base class. The message is written for the person who uploaded the file."""


class UnsupportedFile(ReaderError):
    """The file is not a PDF or a supported image."""


class FileTooLarge(ReaderError):
    """The file is over the size limit."""


class UnreadableFile(ReaderError):
    """The file looks like a PDF or image but could not be read."""


class OcrUnavailable(ReaderError):
    """A scan needs OCR, and Tesseract or Poppler is not installed."""
