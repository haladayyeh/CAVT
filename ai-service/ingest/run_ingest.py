# ai-service/ingest/run_ingest.py
"""One command that builds the whole index (tasks R5 to R8).

From the ai-service folder:
    python -m ingest.run_ingest --check          # only show what the manifest contains
    python -m ingest.run_ingest                  # CAVT_Dummy_Dataset
    python -m ingest.run_ingest --dataset ../CAVT_Hard_Set
    python -m ingest.run_ingest --no-vectors     # keyword index only, no model needed

A file that did not change is skipped, so the second run takes seconds.
Two things are done to what is read, as in ingest.py (the PostgreSQL loader):
  * lines that stand on many documents (the institute's name, the "test data" notice) are left out
    of the text that is embedded; the stored text keeps them;
  * a page that OCR read too badly (under OCR_MIN_CONF, default 50) gets no chunks and is listed
    under NEEDS MANUAL REVIEW.
Steps for each file: read -> OCR if scanned -> chunk -> flag suspicious -> embed ->
save. Then: letters that need a reply, and folder suggestions for new documents.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import logging
import sys
import time
from collections import Counter
from pathlib import Path

from . import boilerplate, quality
from .extract import check_allowed
from .filing import suggest_filing
from .duplicates import mark_duplicates
from .followups import update_followups
from .index import (AI_SERVICE, DEFAULT_DATASET, Embedder, connect, db_path_for,
                    forget_text, import_documents, save_document, stats)
from .manifest import document_rows, load_manifest
from .ocr import file_sha256
from .pipeline import process_file
from .security import is_suspicious
from .textnorm import NORMALIZER, normalize

OCR_CACHE = AI_SERVICE / ".ocr_cache"
INDEX_VERSION = "4"       # raise it to rebuild everything after a code change
                          # 4: PDF words re-joined, better OCR, no boilerplate in the vectors, no unreadable pages
# if normalize() starts behaving differently, everything is indexed again
NORMALIZE_SAMPLE = "أإآ ة ى ؤ ئ ء ـ ُ ٣٬٠٠٠ و2026 ABC مسؤول"
META_FIELDS = ("title", "name", "department", "folder", "level", "owner", "status",
               "version", "date", "review_state", "direction", "in_reply_to", "ref_no")


class ModelMissing(RuntimeError):
    pass


def _meta_hash(doc: dict) -> str:
    values = [INDEX_VERSION, normalize(NORMALIZE_SAMPLE)]
    values += [doc.get(field, "") for field in META_FIELDS]
    return hashlib.sha256(json.dumps(values, ensure_ascii=False).encode()).hexdigest()


def _unchanged(db, doc: dict, vectors_wanted: bool) -> bool:
    row = db.execute("SELECT file_sha256, meta_sha256, unread_pages FROM ingest_state "
                     "WHERE doc_id = ?", [doc["id"]]).fetchone()
    if not row or row[:2] != (doc["sha256"], doc["meta_sha256"]) or row[2]:
        return False
    if vectors_wanted:
        missing = db.execute("SELECT COUNT(*) FROM chunks c LEFT JOIN chunk_vectors v "
                             "ON v.chunk_id = c.id WHERE c.doc_id = ? AND v.chunk_id IS NULL",
                             [doc["id"]]).fetchone()[0]
        return not missing
    return True


def _without_unreadable_pages(doc: dict, result: dict, review: list) -> dict:
    """Chunks of pages that OCR read too badly are dropped; the page itself is kept, marked unread."""
    chunks, bad = quality.drop_unreadable(result["pages"], result["chunks"])
    if not bad:
        return result
    pages = [{**page, "needs_ocr": True} if page["page"] in bad else page for page in result["pages"]]
    lowest = min(page["ocr_conf"] for page in pages if page["page"] in bad)
    review.append([doc["id"], doc.get("title") or doc.get("name") or "", bad, round(lowest, 1)])
    print(f"  REVIEW {doc['id']} ({doc['name']}): page(s) {', '.join(map(str, bad))} read too "
          f"badly by OCR, not indexed", file=sys.stderr)
    return {**result, "pages": pages, "chunks": chunks}


def _boilerplate(db, read: list, unchanged: list[str]) -> set[str]:
    """Lines held by many documents: the ones just read, and the ones left as they were."""
    documents = [[chunk["text"] for chunk in result["chunks"]] for _, _, result in read]
    for doc_id in unchanged:
        documents.append([text for (text,) in db.execute(
            "SELECT text FROM chunks WHERE doc_id = ?", [doc_id])])
    return boilerplate.find(documents)


def read_users(dataset: Path) -> list[tuple]:
    """users.csv of the dataset (id, name, role, department), if it has one."""
    path = dataset / "users.csv"
    if not path.is_file():
        return []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return [(row["id"], row["name"], row["role"], row.get("department") or None)
                for row in csv.DictReader(handle)]


def run(dataset: str | Path, db_path: str | Path, *, embedder=None, ocr: bool = True,
        limit: int | None = None, force: bool = False, max_ocr_pages: int | None = None,
        cache_dir: str | Path | None = OCR_CACHE, rules: list[dict] | None = None) -> dict:
    started = time.perf_counter()
    dataset = check_allowed(dataset)          # refuses any answer_key folder
    documents, _, _ = load_manifest(dataset / "manifest.csv")
    db = connect(db_path)
    users = read_users(dataset)
    import_documents(db, document_rows(documents, {user[0] for user in users}), users)
    indexed, skipped, failed, review = 0, 0, [], []
    selected = documents[:limit]
    read, unchanged = [], []          # files read again (with what was read) / ids left as they were
    for number, doc in enumerate(selected, start=1):          # phase 1: read (and OCR) every file
        try:
            if doc["path"] is None:
                raise FileNotFoundError(f"file not found: {doc['name'] or 'no .docx or .pdf path'}")
            doc["sha256"], doc["meta_sha256"] = file_sha256(doc["path"]), _meta_hash(doc)
            if not force and _unchanged(db, doc, embedder is not None):
                skipped += 1
                unchanged.append(doc["id"])
                continue
            header = {key: doc.get(key) for key in
                      ("title", "department", "status", "version", "date")}
            result = process_file(doc["path"], doc["name"], meta=header, ocr=ocr,
                                  max_ocr_pages=max_ocr_pages, cache_dir=cache_dir)
            result = _without_unreadable_pages(doc, result, review)
            read.append((number, doc, result))
        except (OSError, ValueError, RuntimeError) as error:
            failed.append([doc["id"], str(error)])
            print(f"  FAIL {doc['id']} ({doc['name']}): {error}", file=sys.stderr)

    # lines held by many documents say nothing about one of them: they are not embedded
    common = _boilerplate(db, read, unchanged)
    for number, doc, result in read:                         # phase 2: embed and save
        try:
            chunks = result["chunks"]
            flags = [is_suspicious(chunk["text"]) for chunk in chunks]
            vectors = None
            if embedder is not None and chunks:
                try:
                    vectors = embedder.passages(
                        [boilerplate.for_embedding(chunk["text"], common) for chunk in chunks])
                except (ImportError, OSError) as error:
                    raise ModelMissing(str(error)) from None
            with db:          # one transaction per document
                save_document(db, doc, result["pages"], chunks, vectors, flags)
            indexed += 1
            print(f"  [{number}/{len(selected)}] {doc['id']}: {len(chunks)} chunks",
                  file=sys.stderr)
        except ModelMissing:
            raise
        except (OSError, ValueError, RuntimeError) as error:
            failed.append([doc["id"], str(error)])
            print(f"  FAIL {doc['id']} ({doc['name']}): {error}", file=sys.stderr)

    with db:
        if limit is None:       # forget the text of documents that left the manifest
            known = {doc["id"] for doc in documents}
            for (doc_id,) in db.execute("SELECT id FROM documents").fetchall():
                if doc_id not in known:
                    forget_text(db, doc_id)
    mark_duplicates(db)
    update_followups(db)
    suggest_filing(db, rules)

    seconds = round(time.perf_counter() - started, 1)
    summary = {"indexed": indexed, "skipped": skipped, "failed": failed, "review": review,
               "seconds": seconds}
    with db:
        db.execute("INSERT OR REPLACE INTO meta VALUES ('last_run', ?)", [json.dumps(summary)])
        db.execute("INSERT OR REPLACE INTO meta VALUES ('normalizer', ?)", [NORMALIZER])
        if indexed and not skipped and limit is None:      # a complete run from zero
            db.execute("INSERT OR REPLACE INTO meta VALUES ('full_run', ?)", [json.dumps(summary)])
    summary["totals"] = stats(db)
    db.close()
    return summary


def check(dataset: str | Path) -> int:
    documents, columns, header = load_manifest(check_allowed(dataset) / "manifest.csv")
    print(f"manifest columns: {', '.join(header)}")
    print("matched: " + ", ".join(f"{field}={column}" for field, column in columns.items()))
    missing = [doc for doc in documents if doc["path"] is None]
    print(f"documents: {len(documents)} | files not found: {len(missing)}")
    for field in ("direction", "review_state", "department", "status"):
        counts = Counter(doc.get(field) or "-" for doc in documents)
        print(f"{field}: " + ", ".join(f"{k}={v}" for k, v in counts.most_common()))
    print("first ids: " + ", ".join(doc["id"] for doc in documents[:8]))
    return 1 if missing else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the local index from manifest.csv")
    parser.add_argument("--dataset", default=str(DEFAULT_DATASET),
                        help="folder that holds manifest.csv")
    parser.add_argument("--db", help="default: ai-service/.index/<dataset name>.db; "
                        "or the team database, built first with: python app/build_db.py")
    parser.add_argument("--check", action="store_true", help="show the manifest and stop")
    parser.add_argument("--limit", type=int, help="only the first N documents")
    parser.add_argument("--force", action="store_true", help="index unchanged files too")
    parser.add_argument("--no-vectors", action="store_true", help="no embedding model")
    parser.add_argument("--no-ocr", action="store_true")
    parser.add_argument("--max-ocr-pages", type=int)
    args = parser.parse_args(argv)
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be at least 1")
    logging.basicConfig(format="%(levelname)s: %(message)s")
    try:
        if args.check:
            return check(args.dataset)
        print(f"normalizer: {NORMALIZER}", file=sys.stderr)
        embedder = None if args.no_vectors else Embedder()
        if embedder is not None:
            check_allowed(args.dataset)           # refuse an answer_key folder before anything is loaded
            try:                                  # read all files first, so a missing model shows now
                embedder.passages(["warm up"])
            except (ImportError, OSError) as error:
                raise ModelMissing(str(error)) from None
        summary = run(args.dataset, args.db or db_path_for(args.dataset),
                      embedder=embedder, ocr=not args.no_ocr,
                      limit=args.limit, force=args.force, max_ocr_pages=args.max_ocr_pages)
    except ModelMissing as error:
        print(f"error: the embedding model could not be loaded: {error}\n"
              "Install it (see the guide) or run with --no-vectors.", file=sys.stderr)
        return 2
    except (OSError, ValueError, RuntimeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    totals = summary.pop("totals")
    if summary["review"]:
        print(f"NEEDS MANUAL REVIEW ({len(summary['review'])}):")
        for doc_id, title, pages, lowest in summary["review"]:
            print(f"  {doc_id}  {title}  pages {pages}  lowest confidence {lowest}")
    print(f"indexed: {summary['indexed']} | unchanged: {summary['skipped']} | "
          f"failed: {len(summary['failed'])} | seconds: {summary['seconds']}")
    print(" | ".join(f"{key}: {value}" for key, value in totals.items()))
    return 1 if summary["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
