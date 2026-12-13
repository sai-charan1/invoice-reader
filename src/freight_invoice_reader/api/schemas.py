from __future__ import annotations

from pydantic import BaseModel, Field

from ..models import Document
from ..review import Review


class Health(BaseModel):
    status: str = "ok"
    version: str
    ocr_available: bool
    max_files: int
    max_upload_mb: int


class FileError(BaseModel):
    filename: str
    detail: str


class ExtractResponse(BaseModel):
    documents: list[Document]
    errors: list[FileError] = Field(default_factory=list)


class ExportRequest(BaseModel):
    documents: list[Document] = Field(min_length=1, max_length=200)


class ReviewRequest(BaseModel):
    documents: list[Document] = Field(min_length=1, max_length=200)


class ReviewResponse(BaseModel):
    documents: list[Document]
    reviews: list[Review]
