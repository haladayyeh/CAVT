# ai-service/ingest/duplicates.py
"""Documents that are the same document saved twice (the hard set has X01 = D07).

Two documents are the same when they have the same title, version and date and their
words are mostly the same (Word copy of a PDF, so the layout differs) or the files are
byte for byte the same. The first one in the manifest stays; the others get
documents.duplicate_of = its id, and the three searches in index.py skip them, so the
answer shows one source. A newer version of a document has another version number, so
it is never taken for a copy. Nothing is deleted or moved.
Alone:  python -m ingest.duplicates --dataset ../CAVT_Hard_Set
"""
from __future__ import annotations

import argparse
import re
import sys

from .index import DEFAULT_DATASET, connect, db_path_for
from .textnorm import basic_normalize

SAME_WORDS = 0.6   # share of the words that two copies have in common


def _words(text: str) -> set[str]:
    return set(re.findall(r"\w+", basic_normalize(text)))


def _similar(first: set[str], second: set[str]) -> bool:
    union = first | second
    return bool(union) and len(first & second) / len(union) >= SAME_WORDS


def mark_duplicates(db) -> list[tuple[str, str]]:
    """Fill documents.duplicate_of; returns (copy id, original id) for each copy."""
    rows = db.execute(
        "SELECT d.id, d.title, d.version, d.doc_date, s.file_sha256 FROM documents d "
        "JOIN ingest_state s ON s.doc_id = d.id ORDER BY d.rowid").fetchall()
    db.execute("UPDATE documents SET duplicate_of = NULL")
    words: dict[str, set[str]] = {}

    def text_of(doc_id: str) -> set[str]:
        if doc_id not in words:
            words[doc_id] = _words("\n".join(row[0] for row in db.execute(
                "SELECT text FROM pages WHERE doc_id = ? ORDER BY page", [doc_id])))
        return words[doc_id]

    originals: list[tuple] = []
    found = []
    for row in rows:
        doc_id, title, version, doc_date, sha = row
        key = (basic_normalize(title or ""), version, doc_date)
        same = next((o[0] for o in originals
                     if o[1:4] == (key[0], version, doc_date) and key[0]
                     and (o[4] == sha or _similar(text_of(o[0]), text_of(doc_id)))), None)
        if same:
            db.execute("UPDATE documents SET duplicate_of = ? WHERE id = ?", [same, doc_id])
            found.append((doc_id, same))
        else:
            originals.append((doc_id, key[0], version, doc_date, sha))
    db.commit()
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Find documents saved twice")
    parser.add_argument("--dataset", default=str(DEFAULT_DATASET))
    parser.add_argument("--db")
    args = parser.parse_args(argv)
    found = mark_duplicates(connect(args.db or db_path_for(args.dataset)))
    for copy, original in found:
        print(f"{copy} is a copy of {original}")
    print(f"{len(found)} copy(ies)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
