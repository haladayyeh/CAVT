# ai-service/ingest/pipeline.py
"""extract -> OCR only where needed -> chunk (Data & Indexing, Task 5).

    result = process_file(path, source="SharedFolders/HR/leave.pdf")
    result["chunks"]   # what gets embedded and stored

Nothing here writes to a database or to the dataset. OCR images are temporary.
answer_key rows in a manifest are skipped and never opened.

Run from the ai-service folder:
    python -B -m ingest.pipeline FILE
    python -B -m ingest.pipeline --manifest ../CAVT_Dummy_Dataset/manifest.csv \\
        --limit 5 --max-ocr-pages 2
"""
from __future__ import annotations

import argparse
import csv
import logging
import os
import sys
from pathlib import Path

from .chunk import chunk_pages
from .extract import (SUPPORTED, _locate, check_allowed, extract_pages,
                      has_broken_lam_alef)
from .ocr import DEFAULT_DPI, run_ocr_on_pages


def process_file(path: str | os.PathLike, source: str | None = None, *, meta: dict | None = None,
                 ocr: bool = True, dpi: int = DEFAULT_DPI, batch_size: int = 4,
                 max_ocr_pages: int | None = None,
                 cache_dir: str | os.PathLike | None = None) -> dict:
    """{"source", "pages", "chunks"} for one .docx or .pdf file.

    meta (title, department, status, version, date) becomes the header of each chunk.
    max_ocr_pages is a limit per file; pages over it keep needs_ocr=True.
    """
    pages = extract_pages(path)
    if ocr and Path(path).suffix.lower() == ".pdf":
        for page in pages:
            # some PDFs store "لا" reversed; OCR reads what is printed instead
            if has_broken_lam_alef(page["text"]):
                page["needs_ocr"] = True
    if ocr and any(page["needs_ocr"] for page in pages):
        # run_ocr_on_pages also skips short .docx pages that have no pictures
        pages = run_ocr_on_pages(path, pages, dpi=dpi, batch_size=batch_size,
                                 max_pages=max_ocr_pages, cache_dir=cache_dir)
    source = source or Path(path).name
    return {"source": source, "pages": pages,
            "chunks": chunk_pages(pages, source, meta)}


def manifest_documents(manifest: str | os.PathLike) -> list[dict]:
    """One entry per manifest row; rows that point into answer_key are left out."""
    manifest = check_allowed(manifest)
    if not manifest.is_file():
        raise FileNotFoundError(f"manifest not found: {manifest.name}")
    with manifest.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))

    documents = []
    for line, row in enumerate(rows, start=2):
        values = [value.strip() for value in row.values() if isinstance(value, str)]
        if any("answer_key" in value.casefold() for value in values):
            continue
        names = [value for value in values if value.lower().endswith(SUPPORTED)]
        name, path = _locate(manifest.parent, names)
        documents.append({"line": line, "name": name, "path": path, "values": values})
    return documents


def run_manifest(documents: list[dict], limit: int | None = None, **options):
    """Yield (document, result or None, error text or None), one file at a time."""
    for document in documents[:limit]:
        name = document["name"]
        if document["path"] is None:
            yield document, None, f"file not found: {name}" if name else "no .docx or .pdf path"
            continue
        try:
            result = process_file(document["path"], name.replace("\\", "/"), **options)
        except (OSError, ValueError, RuntimeError) as error:
            yield document, None, str(error)
            continue
        yield document, result, None


def _summary(documents: list[dict], limit: int | None, verbose: bool, options: dict) -> int:
    total = dict.fromkeys(("files", "pages", "chunks", "ocr", "pending", "empty", "failed"), 0)
    for document, result, error in run_manifest(documents, limit, **options):
        if error:
            total["failed"] += 1
            print(f"  FAIL line {document['line']} ({document['name']}): {error}", file=sys.stderr)
            continue
        pages, chunks = result["pages"], result["chunks"]
        total["files"] += 1
        total["pages"] += len(pages)
        total["chunks"] += len(chunks)
        total["ocr"] += sum(page["ocr_conf"] is not None for page in pages)
        total["pending"] += sum(page["needs_ocr"] for page in pages)
        total["empty"] += sum(not page["text"].strip() for page in pages)
        if verbose:
            print(f"  {result['source']}: pages {len(pages)}, chunks {len(chunks)}",
                  file=sys.stderr)
    print(f"files: {total['files']} | pages: {total['pages']} | chunks: {total['chunks']} | "
          f"OCR pages: {total['ocr']} | still need OCR: {total['pending']} | "
          f"empty pages: {total['empty']} | failed: {total['failed']}")
    return 1 if total["failed"] else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="extract -> OCR -> chunk (read-only)")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("file", nargs="?")
    target.add_argument("--manifest")
    parser.add_argument("--limit", type=int, help="only the first N files of the manifest")
    parser.add_argument("--no-ocr", action="store_true")
    parser.add_argument("--max-ocr-pages", type=int, help="OCR at most N pages per file")
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--dpi", type=int, default=DEFAULT_DPI)
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args(argv)
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be at least 1")
    logging.basicConfig(format="%(levelname)s: %(message)s")
    options = {"ocr": not args.no_ocr, "dpi": args.dpi, "batch_size": args.batch_size,
               "max_ocr_pages": args.max_ocr_pages}
    try:
        if args.manifest:
            documents = manifest_documents(args.manifest)
            if not any(document["path"] for document in documents):
                print("no .docx or .pdf file from this manifest was found")
                return 2
            return _summary(documents, args.limit, args.verbose, options)
        result = process_file(args.file, **options)
    except (OSError, ValueError, RuntimeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    for chunk in result["chunks"]:
        print(f"--- chunk {chunk['chunk_index']} (page {chunk['page']}, "
              f"ocr_conf={chunk['ocr_conf']}) ---\n{chunk['text']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
