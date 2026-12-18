# ai-service/ingest/ingest.py
"""Load sample data into Postgres: documents + chunks + embeddings. AI team owns this file.

Usage:  python -m ingest.ingest data/sample/documents.jsonl
        python -m ingest.ingest --dry-run data/cavt_dummy/documents.jsonl   (no database, no model)
Each line follows docs/data-format.md. A record has either "text" or "file"
(.pdf or .docx, relative to the jsonl).

Besides documents and chunks it fills what docs/ai-team.md asks of the reader:
  * reply_status / due_date of the letters (adapters.followup_fields);
  * one 'file_document' row in pending_actions for every new upload that a rule of the
    classification guide matches (adapters.filing_payload). Nothing is moved.
--dry-run reads everything and prints what would be written, and writes nothing.
"""
import argparse
import contextlib
import json
import logging
import sys
from pathlib import Path

from app import config, embeddings

from .adapters import PROPOSER, filing_payload, followup_fields, page_text
from .chunk import chunk_pages
from .extract import check_allowed
from .pipeline import process_file

OCR_DPI = 300
OCR_CACHE = Path(__file__).resolve().parents[1] / ".ocr_cache"
DOC_COLUMNS = ["id", "source", "external_ref", "title", "lang", "department", "folder_path", "doc_type",
               "status", "version_group", "version_label", "supersedes_id", "doc_date", "classification_level",
               "classification", "allowed_roles", "owner", "tags", "uploaded_by", "correspondent", "direction",
               "reply_status", "due_date", "file_path"]


def read_record(rec: dict, base: Path) -> tuple[list[dict], list[dict]]:
    """(pages, chunks) of one record, taken from its file or from its text."""
    meta = {"title": rec.get("title"), "department": rec.get("department"),
            "status": rec.get("status"), "version": rec.get("version_label"),
            "date": rec.get("doc_date")}
    if rec.get("file"):
        result = process_file(base / rec["file"], source=rec["file"], meta=meta, dpi=OCR_DPI,
                              cache_dir=OCR_CACHE)
        return result["pages"], result["chunks"]
    pages = [{"page": 1, "text": rec["text"], "ocr_conf": None}]
    return pages, chunk_pages(pages, "record", meta)


def confidence(value: float | None) -> float | None:
    """The database keeps OCR confidence as 0-1; the OCR module reports 0-100."""
    return None if value is None else round(value / 100, 3)


def save(conn, rec: dict, pages: list[dict], chunks: list[dict], vectors: list) -> None:
    confs = [confidence(p["ocr_conf"]) for p in pages if p["ocr_conf"] is not None]
    cols = [c for c in DOC_COLUMNS if c in rec]
    # a second run keeps the metadata of the record and refreshes what the reader found
    conn.execute(
        f"INSERT INTO documents ({', '.join(cols)}, ocr_confidence) VALUES ({', '.join(['%s'] * len(cols))}, %s) "
        "ON CONFLICT (id) DO UPDATE SET ocr_confidence = EXCLUDED.ocr_confidence, "
        "reply_status = COALESCE(EXCLUDED.reply_status, documents.reply_status), "
        "due_date = COALESCE(EXCLUDED.due_date, documents.due_date)",
        [rec[c] for c in cols] + [min(confs) if confs else None])
    # running the script again replaces the chunks instead of adding a second copy
    conn.execute("DELETE FROM chunks WHERE document_id = %s", [rec["id"]])
    for piece, vector in zip(chunks, vectors):
        conn.execute(
            "INSERT INTO chunks (document_id, chunk_index, page, text, lang, ocr_confidence, embedding) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s::vector)",
            [rec["id"], piece["chunk_index"], piece["page"], piece["text"], rec.get("lang"),
             confidence(piece["ocr_conf"]), str(vector)])


def save_filing(conn, doc_id: str, payload: dict) -> None:
    """One pending suggestion per document. A suggestion somebody already reviewed is not made again."""
    conn.execute("DELETE FROM pending_actions WHERE document_id = %s AND type = 'file_document' "
                 "AND proposed_by = %s AND status = 'pending'", [doc_id, PROPOSER])
    conn.execute(
        "INSERT INTO pending_actions (type, document_id, payload, proposed_by) "
        "SELECT 'file_document', %s, %s::jsonb, %s "
        "WHERE NOT EXISTS (SELECT 1 FROM pending_actions WHERE document_id = %s "
        "AND type = 'file_document' AND proposed_by = %s AND status <> 'pending')",
        [doc_id, json.dumps(payload, ensure_ascii=False), PROPOSER, doc_id, PROPOSER])


def describe(rec: dict, chunks: list[dict], pages: list[dict], payload: dict | None) -> str:
    unread = sum(p.get("needs_ocr", False) for p in pages)
    parts = [f"({len(chunks)} chunks)"]
    if rec.get("reply_status") or rec.get("due_date"):
        parts.append(f"reply={rec.get('reply_status') or '-'} due={rec.get('due_date') or '-'}")
    if payload:
        parts.append(f"file -> {payload['suggestedFolder']} ({payload['confidence']})")
    if unread:
        parts.append(f"WARNING: {unread} page(s) not read by OCR")
    return "  ".join(parts)


def main(jsonl: str, dry_run: bool = False):
    check_allowed(jsonl)
    base = Path(jsonl).parent
    records = [json.loads(line) for line in Path(jsonl).read_text(encoding="utf-8").splitlines() if line.strip()]
    failed = suggested = 0
    if dry_run:
        connection = contextlib.nullcontext()
    else:
        import psycopg
        connection = psycopg.connect(config.DATABASE_URL)
    with connection as conn:
        for rec in records:
            try:
                pages, chunks = read_record(rec, base)
            except (OSError, ValueError, RuntimeError) as error:  # skip this file, keep the rest
                failed += 1
                print(f"FAIL {rec['title']}: {error}")
                continue
            rec = {**rec, **followup_fields(rec, pages)}
            payload = filing_payload(rec, page_text(pages))
            suggested += payload is not None
            if not dry_run:
                vectors = embeddings.embed([c["text"] for c in chunks]) if chunks else []
                try:
                    # a savepoint per record: a record the database refuses (e.g. a newer version whose
                    # older version failed to read) is skipped, and the records already saved stay
                    with conn.transaction():
                        save(conn, rec, pages, chunks, vectors)
                        if payload:
                            save_filing(conn, rec["id"], payload)
                except psycopg.Error as error:
                    failed += 1
                    print(f"FAIL {rec['title']}: {type(error).__name__}: {str(error).splitlines()[0]}")
                    continue
            print(f"{'dry' if dry_run else 'ok '}  {rec['title']}  {describe(rec, chunks, pages, payload)}")
    if dry_run:
        print(f"dry run: {len(records) - failed} read, {suggested} filing suggestion(s), nothing written")
    if failed:
        sys.exit(f"{failed} record(s) failed")


if __name__ == "__main__":
    logging.basicConfig(format="%(levelname)s: %(message)s")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("jsonl", nargs="?", default="data/sample/documents.jsonl")
    parser.add_argument("--dry-run", action="store_true", help="read and print, write nothing")
    arguments = parser.parse_args()
    main(arguments.jsonl, arguments.dry_run)
