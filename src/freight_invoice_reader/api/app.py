"""The web app: JSON API under /api/v1 and the single-page UI at /."""

from __future__ import annotations

import logging
import time
import uuid
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from .. import __version__
from ..config import Settings, get_settings
from ..errors import FileTooLarge, OcrUnavailable, ReaderError
from ..export.xlsx import csv_bytes, workbook_bytes
from ..extract import ocr
from ..parse.document import recheck
from ..review import review_batch
from ..service import read_bytes, read_path
from .schemas import ExportRequest, ExtractResponse, FileError, Health, ReviewRequest, ReviewResponse

STATIC = Path(__file__).parent / "static"
SAMPLE = Path(__file__).parent.parent / "sample" / "sample-invoice.pdf"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

log = logging.getLogger("freight_invoice_reader.api")

CSP = (
    "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
    "font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
)


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()
    logging.basicConfig(level=cfg.log_level, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    app = FastAPI(title="Freight invoice reader", version=__version__, docs_url="/api/docs", redoc_url=None)

    @app.middleware("http")
    async def headers_and_logging(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
        started = time.perf_counter()
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store" if request.url.path.startswith("/api/") else "no-cache"
        if not request.url.path.startswith("/api/docs") and not request.url.path.startswith("/openapi"):
            response.headers["Content-Security-Policy"] = CSP
        log.info(
            "%s %s %s %.0fms id=%s",
            request.method,
            request.url.path,
            response.status_code,
            (time.perf_counter() - started) * 1000,
            request_id,
        )
        return response

    @app.exception_handler(ReaderError)
    async def reader_error(_: Request, exc: ReaderError) -> JSONResponse:
        code = 413 if isinstance(exc, FileTooLarge) else 503 if isinstance(exc, OcrUnavailable) else 422
        return JSONResponse({"detail": str(exc)}, status_code=code)

    @app.get("/api/v1/health", response_model=Health)
    async def health() -> Health:
        return Health(
            version=__version__, ocr_available=ocr.available(), max_files=cfg.max_files, max_upload_mb=cfg.max_upload_mb
        )

    @app.post("/api/v1/extract", response_model=ExtractResponse)
    async def extract(
        files: Annotated[list[UploadFile], File(description="PDF, PNG, JPG or TIFF files")],
    ) -> ExtractResponse:
        if not files:
            raise HTTPException(422, "Add at least one file.")
        if len(files) > cfg.max_files:
            raise HTTPException(413, f"Send at most {cfg.max_files} files at a time.")
        out = ExtractResponse(documents=[])
        for upload in files:
            name = Path(upload.filename or "file").name
            data = await upload.read(cfg.max_upload_bytes + 1)
            try:
                out.documents.append(await run_in_threadpool(read_bytes, data, name, cfg))
            except ReaderError as e:
                out.errors.append(FileError(filename=name, detail=str(e)))
        return out

    @app.get("/api/v1/sample", response_model=ExtractResponse)
    async def sample() -> ExtractResponse:
        doc = await run_in_threadpool(read_path, SAMPLE, cfg)
        doc.filename = "sample-invoice.pdf"
        return ExtractResponse(documents=[doc])

    @app.post("/api/v1/review", response_model=ReviewResponse)
    async def review(body: ReviewRequest) -> ReviewResponse:
        """Re-check documents after an edit and compare them with each other."""
        docs = [recheck(d) for d in body.documents]
        return ReviewResponse(documents=docs, reviews=review_batch(docs))

    @app.post("/api/v1/export")
    async def export(body: ExportRequest, format: Literal["xlsx", "csv"] = "xlsx") -> Response:
        docs = [recheck(d) for d in body.documents]
        if format == "csv":
            return Response(
                csv_bytes(docs),
                media_type="text/csv; charset=utf-8",
                headers={"Content-Disposition": 'attachment; filename="invoices.csv"'},
            )
        data = await run_in_threadpool(workbook_bytes, docs)
        return Response(data, media_type=XLSX, headers={"Content-Disposition": 'attachment; filename="invoices.xlsx"'})

    @app.get("/", include_in_schema=False)
    async def index() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    app.mount("/assets", StaticFiles(directory=STATIC), name="assets")
    return app


app = create_app()
