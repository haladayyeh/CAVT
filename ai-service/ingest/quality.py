# ai-service/ingest/quality.py
"""Keep a page that OCR could not read out of the index, and say which documents need a person.

A badly read scan is not empty: it is hundreds of short fragments ("Oe, 5 م rae. SAG"). They
take places in the search results and an answer built on them is wrong. ocr.py already reports
how sure it is (0-100 per page); here that number is used.

Only functions on plain dicts: no database, no model.
"""
from __future__ import annotations

import os

MIN_CONF = float(os.getenv("OCR_MIN_CONF", "50"))   # 0-100, as ocr.py reports it


def unreadable_pages(pages: list[dict], minimum: float | None = None) -> list[int]:
    """Page numbers whose OCR confidence is under the minimum. Pages that are not OCR are never listed."""
    minimum = MIN_CONF if minimum is None else minimum
    return [p["page"] for p in pages
            if p.get("ocr_conf") is not None and p["ocr_conf"] < minimum]


def drop_unreadable(pages: list[dict], chunks: list[dict],
                    minimum: float | None = None) -> tuple[list[dict], list[int]]:
    """(chunks without the ones of unreadable pages, numbered again from 0 ; the unreadable pages)."""
    bad = unreadable_pages(pages, minimum)
    if not bad:
        return chunks, []
    kept = [{**c, "chunk_index": i} for i, c in enumerate(c for c in chunks if c["page"] not in bad)]
    return kept, bad
