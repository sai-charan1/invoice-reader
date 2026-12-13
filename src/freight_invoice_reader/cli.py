"""Command line: read a folder of invoices into a spreadsheet, or start the web app."""

from __future__ import annotations

import argparse
import logging
import sys
from collections.abc import Sequence
from pathlib import Path

from . import __version__
from .errors import ReaderError
from .export import write_workbook
from .models import Document
from .service import read_path

SUFFIXES = {".pdf", ".png", ".jpg", ".jpeg", ".tif", ".tiff"}


def collect(paths: Sequence[str]) -> list[Path]:
    files: list[Path] = []
    for p in map(Path, paths):
        if p.is_dir():
            files += sorted(f for f in p.iterdir() if f.suffix.lower() in SUFFIXES)
        elif p.exists():
            files.append(p)
        else:
            print(f"Not found: {p}", file=sys.stderr)
    return files


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="freight-invoice-reader", description=__doc__)
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="command", required=True)

    rd = sub.add_parser("read", help="read files or folders into a spreadsheet")
    rd.add_argument("paths", nargs="+", help="PDF or image files, or folders of them")
    rd.add_argument("-o", "--out", default="invoices.xlsx", help="spreadsheet to write (default: invoices.xlsx)")

    sv = sub.add_parser("serve", help="start the web app")
    sv.add_argument("--host", default="127.0.0.1")
    sv.add_argument("--port", type=int, default=8000)

    args = ap.parse_args(argv)
    if args.command == "serve":
        import uvicorn

        uvicorn.run("freight_invoice_reader.api.app:app", host=args.host, port=args.port)
        return 0

    logging.basicConfig(level=logging.WARNING)
    files = collect(args.paths)
    if not files:
        print("No files to read.", file=sys.stderr)
        return 1
    docs: list[Document] = []
    for f in files:
        try:
            docs.append(read_path(f))
        except (ReaderError, OSError) as e:
            print(f"Could not read {f}: {e}", file=sys.stderr)
    out = write_workbook(docs, args.out)
    review = sum(1 for d in docs if d.warnings)
    print(f"Read {len(docs)} of {len(files)} files; {review} flagged for review. Wrote {out}")
    return 0 if docs else 1


if __name__ == "__main__":
    raise SystemExit(main())
