# ai-service/ingest/index.py
"""The index (task R5): one SQLite file with chunks, keyword and meaning search.

Table shapes are the ones of the team contract: section 3 of the work split and
app/schema.sql (users, documents, chunks, chunks_fts, chunks_tri, chunk_vectors,
pending_requests). The file is either the database the team already built with
app/build_db.py (pass --db app/data/cavt.db: this code only fills chunks, vectors,
reply deadlines and filing suggestions) or its own file in ai-service/.index/, which
holds the same tables (do not commit it: it holds the text of the documents).

Look inside it, from the ai-service folder:
    python -m ingest.index --stats
    python -m ingest.index --search "المشتريات"
    python -m ingest.index --show D77          # the text that was read
    python -m ingest.index --chunks D01        # how it was cut
    python -m ingest.index --suspicious
    python -m ingest.index --followups
    python -m ingest.index --pending
Add --dataset ../CAVT_Hard_Set for the hard set.
"""
from __future__ import annotations

import argparse
import re
import sqlite3
import struct
import sys
from pathlib import Path

from .textnorm import normalize

EMBED_MODEL = "intfloat/multilingual-e5-small"
assert "cloud" not in EMBED_MODEL
AI_SERVICE = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = AI_SERVICE.parent / "CAVT_Dummy_Dataset"

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY, name TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('موظف', 'مدير', 'طالب', 'أدمن')), department TEXT);
CREATE TABLE IF NOT EXISTS documents (
    id              TEXT PRIMARY KEY,
    title           TEXT NOT NULL,
    source_system   TEXT NOT NULL CHECK (source_system IN ('DIWAN', 'SharedFolders')),
    department      TEXT,
    level           INTEGER CHECK (level IS NULL OR level BETWEEN 0 AND 3),
    status          TEXT CHECK (status IS NULL OR status IN ('معتمد', 'مسودة', 'مُلغى', 'غير مؤكد')),
    version         INTEGER,
    supersedes      TEXT REFERENCES documents(id) DEFERRABLE INITIALLY DEFERRED,
    doc_date        TEXT,
    owner           TEXT,
    language        TEXT NOT NULL CHECK (language IN ('ar', 'en')),
    format          TEXT NOT NULL CHECK (format IN ('docx', 'pdf-text', 'pdf-scan')),
    doc_type        TEXT,
    file_path       TEXT NOT NULL UNIQUE,
    tags            TEXT,
    direction       TEXT,
    counterparty    TEXT,
    ref_no          TEXT,
    in_reply_to     TEXT,
    in_reply_to_doc TEXT REFERENCES documents(id) DEFERRABLE INITIALLY DEFERRED,
    uploaded_by     TEXT REFERENCES users(id),
    review_state    TEXT NOT NULL DEFAULT 'approved' CHECK (review_state IN ('approved', 'pending_review')));
CREATE INDEX IF NOT EXISTS idx_documents_access ON documents (department, level, status);
CREATE INDEX IF NOT EXISTS idx_documents_reply ON documents (in_reply_to_doc);
CREATE TABLE IF NOT EXISTS chunks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_id      TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    chunk_no    INTEGER NOT NULL,
    page        INTEGER NOT NULL,
    section     TEXT,
    text        TEXT NOT NULL,
    text_norm   TEXT NOT NULL,
    conf_ocr    REAL,
    suspicious  INTEGER NOT NULL DEFAULT 0,
    file_sha256 TEXT NOT NULL,
    UNIQUE (doc_id, chunk_no));
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
    text_norm, content='chunks', content_rowid='id',
    tokenize='unicode61 remove_diacritics 2');
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_tri USING fts5(
    text_norm, content='chunks', content_rowid='id', tokenize='trigram');
CREATE TRIGGER IF NOT EXISTS chunks_added AFTER INSERT ON chunks BEGIN
    INSERT INTO chunks_fts(rowid, text_norm) VALUES (new.id, new.text_norm);
    INSERT INTO chunks_tri(rowid, text_norm) VALUES (new.id, new.text_norm);
END;
CREATE TRIGGER IF NOT EXISTS chunks_removed AFTER DELETE ON chunks BEGIN
    INSERT INTO chunks_fts(chunks_fts, rowid, text_norm) VALUES ('delete', old.id, old.text_norm);
    INSERT INTO chunks_tri(chunks_tri, rowid, text_norm) VALUES ('delete', old.id, old.text_norm);
END;
CREATE TABLE IF NOT EXISTS chunk_vectors (
    chunk_id INTEGER PRIMARY KEY REFERENCES chunks(id) ON DELETE CASCADE,
    vec BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS pending_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    requested_by TEXT NOT NULL REFERENCES users(id),
    doc_id TEXT NOT NULL REFERENCES documents(id),
    action TEXT NOT NULL CHECK (action IN ('classify', 'move', 'approve_folder')),
    proposed_department TEXT, proposed_folder TEXT,
    proposed_level INTEGER CHECK (proposed_level IS NULL OR proposed_level BETWEEN 0 AND 3),
    proposed_owner TEXT, reason TEXT,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected')),
    reviewed_by TEXT REFERENCES users(id), reviewed_at TEXT);
-- what only this code needs: the text of every page, and what it knew when it read the file
CREATE TABLE IF NOT EXISTS pages (
    doc_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    page INTEGER NOT NULL, text TEXT NOT NULL, ocr_conf REAL, needs_ocr INTEGER NOT NULL,
    has_images INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (doc_id, page));
CREATE TABLE IF NOT EXISTS ingest_state (
    doc_id TEXT PRIMARY KEY REFERENCES documents(id) ON DELETE CASCADE,
    file_sha256 TEXT NOT NULL, meta_sha256 TEXT NOT NULL, unread_pages INTEGER NOT NULL);
"""
# what is added to documents: reply_deadline (work split), the flag behind it, and the id
# of the document that this one is a copy of (duplicates.py)
EXTRA_COLUMNS = (("reply_deadline", "TEXT"), ("needs_follow_up", "INTEGER NOT NULL DEFAULT 0"),
                 ("duplicate_of", "TEXT"))


def db_path_for(dataset: str | Path) -> Path:
    return AI_SERVICE / ".index" / f"{Path(dataset).resolve().name}.db"


def _columns(db: sqlite3.Connection, table: str) -> list[str]:
    return [row[1] for row in db.execute(f"PRAGMA table_info({table})")]


def connect(path: str | Path) -> sqlite3.Connection:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.execute("PRAGMA foreign_keys = ON")
    if "file_sha256" in _columns(db, "documents"):
        raise RuntimeError(f"{path.name} was made by an older version: delete it and run again")
    old = _columns(db, "chunks")
    if old and "text_norm" not in old:
        # app/build_db.py makes an empty chunks table with only id, doc_id, chunk_no, text
        if db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]:
            raise RuntimeError("the chunks table has the old shape and is not empty")
        db.execute("DROP TABLE chunks")
    db.executescript(SCHEMA)
    for name, kind in EXTRA_COLUMNS:
        if name not in _columns(db, "documents"):
            db.execute(f"ALTER TABLE documents ADD COLUMN {name} {kind}")
    return db


def import_documents(db: sqlite3.Connection, rows: list[tuple], users: list[tuple]) -> int:
    """Add the documents (and users) the database does not know yet; returns how many.

    With the database from app/build_db.py nothing is added: its rows stay as they are.
    """
    before = db.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
    with db:
        db.executemany("INSERT OR IGNORE INTO users VALUES (?,?,?,?)", users)
        db.executemany("INSERT OR IGNORE INTO documents (id, title, source_system, department, "
                       "level, status, version, supersedes, doc_date, owner, language, format, "
                       "doc_type, file_path, tags, direction, counterparty, ref_no, in_reply_to, "
                       "in_reply_to_doc, uploaded_by, review_state) VALUES ("
                       + ",".join("?" * 22) + ")", rows)
    return db.execute("SELECT COUNT(*) FROM documents").fetchone()[0] - before


class Embedder:
    """multilingual-e5-small on the CPU; loaded on first use."""

    def __init__(self, name: str = EMBED_MODEL):
        if "cloud" in name.lower():
            raise ValueError("cloud models are not allowed")
        self.name, self._model = name, None

    def _encode(self, texts: list[str]):
        if self._model is None:
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(self.name, device="cpu")
        return self._model.encode(texts, normalize_embeddings=True, batch_size=16)

    def passages(self, texts: list[str]):
        return self._encode(["passage: " + text for text in texts])   # e5 needs the prefix

    def query(self, text: str):
        return self._encode(["query: " + text])[0]


def pack(vector) -> bytes:
    values = [float(x) for x in vector]
    return struct.pack(f"<{len(values)}e", *values)          # e = float16


def unpack(blob: bytes) -> tuple[float, ...]:
    return struct.unpack(f"<{len(blob) // 2}e", blob)


def forget_text(db: sqlite3.Connection, doc_id: str) -> None:
    """Remove what was read from a file (chunks, vectors, pages); the document row stays."""
    db.execute("DELETE FROM chunks WHERE doc_id = ?", [doc_id])
    db.execute("DELETE FROM pages WHERE doc_id = ?", [doc_id])
    db.execute("DELETE FROM ingest_state WHERE doc_id = ?", [doc_id])
    db.execute("UPDATE documents SET needs_follow_up = 0, reply_deadline = NULL WHERE id = ?",
               [doc_id])


def save_document(db: sqlite3.Connection, doc: dict, pages: list[dict], chunks: list[dict],
                  vectors, suspicious: list[bool]) -> None:
    """Replace everything read from one document."""
    forget_text(db, doc["id"])
    unread = sum(1 for page in pages if page.get("needs_ocr"))
    db.execute("INSERT INTO ingest_state VALUES (?,?,?,?)",
               [doc["id"], doc["sha256"], doc["meta_sha256"], unread])
    for page in pages:
        db.execute("INSERT INTO pages VALUES (?,?,?,?,?,?)",
                   [doc["id"], page["page"], page["text"], page.get("ocr_conf"),
                    int(bool(page.get("needs_ocr"))), int(bool(page.get("has_images")))])
    for number, chunk in enumerate(chunks, start=1):
        cursor = db.execute(
            "INSERT INTO chunks (doc_id, chunk_no, page, section, text, text_norm, conf_ocr, "
            "suspicious, file_sha256) VALUES (?,?,?,?,?,?,?,?,?)",
            [doc["id"], number, chunk["page"], chunk.get("section"), chunk["text"],
             normalize(chunk["text"]), chunk.get("ocr_conf"), int(suspicious[number - 1]),
             doc["sha256"]])
        if vectors is not None:
            db.execute("INSERT INTO chunk_vectors VALUES (?,?)",
                       [cursor.lastrowid, pack(vectors[number - 1])])


def _terms(query: str) -> list[str]:
    return re.findall(r"\w+", normalize(query))


def _fts(db, table: str, terms: list[str], limit: int) -> list[tuple[str, int, float]]:
    if not terms:
        return []
    match = " OR ".join(f'"{term}"' for term in terms)
    rows = db.execute(
        f"SELECT c.doc_id, c.page, bm25({table}) FROM {table} JOIN chunks c ON c.id = {table}.rowid "
        f"JOIN documents d ON d.id = c.doc_id "
        f"WHERE {table} MATCH ? AND d.duplicate_of IS NULL ORDER BY bm25({table}) LIMIT ?",
        [match, limit])
    return [(doc_id, page, -score) for doc_id, page, score in rows]


def keyword_search(db, query: str, limit: int = 30):
    """Whole words."""
    return _fts(db, "chunks_fts", _terms(query), limit)


def part_search(db, query: str, limit: int = 30):
    """Parts of words (3 letters or more), so المشتريات is found inside بالمشتريات."""
    return _fts(db, "chunks_tri", [t for t in _terms(query) if len(t) >= 3], limit)


def meaning_search(db, vector, limit: int = 30):
    query = [float(x) for x in vector]
    scored = []
    for doc_id, page, blob in db.execute(
            "SELECT c.doc_id, c.page, v.vec FROM chunk_vectors v JOIN chunks c ON c.id = v.chunk_id "
            "JOIN documents d ON d.id = c.doc_id WHERE d.duplicate_of IS NULL"):
        scored.append((doc_id, page, sum(a * b for a, b in zip(query, unpack(blob)))))
    return sorted(scored, key=lambda row: -row[2])[:limit]


def top_documents(results, limit: int = 5) -> list[tuple[str, int, float]]:
    best: dict[str, tuple[str, int, float]] = {}
    for row in results:
        best.setdefault(row[0], row)
    return list(best.values())[:limit]


RRF_K = 60
PHRASE_BONUS = 0.03     # the question appears as written, words in the same order
TITLE_BONUS = 0.02      # every word of the question is in the title of the document
STATUS_BONUS = {"معتمد": 0.01, "مسودة": -0.005, "مُلغى": -0.01, "غير مؤكد": -0.005}


def search(db, query: str, vector=None, limit: int = 5) -> list[tuple[str, int, float]]:
    """The three searches together: (document, page, score), best first, one row per document.

    Each search gives a ranking; the rankings are added (reciprocal rank fusion), then
    small nudges settle ties between near-identical documents: the question written
    as it is in a chunk, all its words in the title, and an approved document over a
    draft or an obsolete version. The answer stage may rank differently and ignore this function.
    """
    rankings = [top_documents(keyword_search(db, query), 100), top_documents(part_search(db, query), 100)]
    if vector is not None:
        rankings.append(top_documents(meaning_search(db, vector), 100))
    scores: dict[str, float] = {}
    pages: dict[str, int] = {}
    for ranking in rankings:
        for rank, (doc_id, page, _) in enumerate(ranking):
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (RRF_K + rank)
            pages.setdefault(doc_id, page)
    words = _terms(query)
    terms = set(words)
    phrase = f"%{' '.join(words)}%"
    for doc_id in scores if len(words) > 1 else ():
        if db.execute("SELECT 1 FROM chunks WHERE doc_id = ? AND text_norm LIKE ? LIMIT 1",
                      [doc_id, phrase]).fetchone():
            scores[doc_id] += PHRASE_BONUS
    for doc_id, title, status in db.execute(
            "SELECT id, title, status FROM documents WHERE id IN (%s)" % ",".join("?" * len(scores)),
            list(scores)) if scores else ():
        if terms and terms <= set(_terms(title or "")):
            scores[doc_id] += TITLE_BONUS
        scores[doc_id] += STATUS_BONUS.get(status or "", 0.0)
    best = sorted(scores, key=lambda doc_id: -scores[doc_id])[:limit]
    return [(doc_id, pages[doc_id], round(scores[doc_id], 4)) for doc_id in best]


def stats(db) -> dict:
    one = lambda sql: db.execute(sql).fetchone()[0]
    longest = max((len(text.split()) for (text,) in db.execute("SELECT text FROM chunks")), default=0)
    return {"documents": one("SELECT COUNT(*) FROM documents"),
            "chunks": one("SELECT COUNT(*) FROM chunks"),
            "vectors": one("SELECT COUNT(*) FROM chunk_vectors"),
            "chunks without page": one("SELECT COUNT(*) FROM chunks WHERE page IS NULL"),
            "longest chunk (words)": longest,
            "documents with unread pages": one("SELECT COUNT(*) FROM ingest_state WHERE unread_pages > 0"),
            "suspicious chunks": one("SELECT COUNT(*) FROM chunks WHERE suspicious = 1"),
            "need follow-up": one("SELECT COUNT(*) FROM documents WHERE needs_follow_up = 1"),
            "filing suggestions": one("SELECT COUNT(*) FROM pending_requests")}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Look inside the local index")
    parser.add_argument("--dataset", default=str(DEFAULT_DATASET))
    parser.add_argument("--db", help="default: ai-service/.index/<dataset name>.db")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--stats", action="store_true")
    action.add_argument("--search", metavar="TEXT")
    action.add_argument("--show", metavar="DOC_ID")
    action.add_argument("--chunks", metavar="DOC_ID")
    action.add_argument("--suspicious", action="store_true")
    action.add_argument("--followups", action="store_true")
    action.add_argument("--pending", action="store_true")
    parser.add_argument("--no-vectors", action="store_true", help="skip the meaning search")
    args = parser.parse_args(argv)
    path = Path(args.db) if args.db else db_path_for(args.dataset)
    if not path.is_file():
        print(f"no index at {path.name}: run `python -m ingest.run_ingest` first", file=sys.stderr)
        return 2
    db = connect(path)

    if args.stats:
        for key, value in stats(db).items():
            print(f"{key}: {value}")
    elif args.search:
        found = {"words": keyword_search(db, args.search), "word parts": part_search(db, args.search)}
        vector = None
        if not args.no_vectors and db.execute("SELECT 1 FROM chunk_vectors LIMIT 1").fetchone():
            try:
                vector = Embedder().query(args.search)
                found["meaning"] = meaning_search(db, vector)
            except ImportError:
                print("meaning search needs sentence-transformers", file=sys.stderr)
        for kind, results in found.items():
            line = ", ".join(f"{d} (p{p})" for d, p, _ in top_documents(results))
            print(f"{kind}: {line or 'nothing'}")
        line = ", ".join(f"{d} (p{p})" for d, p, _ in search(db, args.search, vector))
        print(f"together: {line or 'nothing'}")
    elif args.show:
        rows = db.execute("SELECT page, ocr_conf, text FROM pages WHERE doc_id = ? ORDER BY page",
                          [args.show]).fetchall()
        if not rows:
            print(f"no document {args.show}", file=sys.stderr)
            return 1
        for page, confidence, text in rows:
            print(f"--- page {page} (ocr_conf={confidence}) ---\n{text}")
    elif args.chunks:
        rows = db.execute("SELECT chunk_no, page, section, suspicious, text FROM chunks "
                          "WHERE doc_id = ? ORDER BY chunk_no", [args.chunks]).fetchall()
        for number, page, section, suspicious, text in rows:
            print(f"--- chunk {number} (page {page}, {len(text.split())} words, "
                  f"section={section or '-'}, suspicious={suspicious}) ---\n{text}")
        if not rows:
            print(f"no chunks for {args.chunks}", file=sys.stderr)
            return 1
    elif args.suspicious:
        for row in db.execute("SELECT DISTINCT doc_id FROM chunks WHERE suspicious = 1 ORDER BY 1"):
            print(row[0])
    elif args.followups:
        for doc_id, direction, deadline in db.execute(
                "SELECT id, direction, reply_deadline FROM documents "
                "WHERE needs_follow_up = 1 ORDER BY reply_deadline IS NULL, reply_deadline, id"):
            print(f"{doc_id}  {direction}  deadline: {deadline or '-'}")
    else:
        for row in db.execute("SELECT doc_id, proposed_folder, proposed_department, proposed_level, "
                              "proposed_owner, reason FROM pending_requests "
                              "WHERE action = 'classify' ORDER BY doc_id"):
            print(f"{row[0]} -> folder: {row[1]} | department: {row[2]} | level: {row[3]} | "
                  f"owner: {row[4]} | {row[5]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
