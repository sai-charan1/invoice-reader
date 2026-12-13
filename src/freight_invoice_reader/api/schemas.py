from __future__ import annotations

from pydantic import BaseModel, Field

from ..models import Document


class Health(BaseModel):
    status: str = "ok"
    version: str
    ocr_available: bool


class FileError(BaseModel):
    filename: str
    detail: str


class ExtractResponse(BaseModel):
    documents: list[Document]
    errors: list[FileError] = Field(default_factory=list)


class ExportRequest(BaseModel):
    documents: list[Document] = Field(min_length=1, max_length=200)
