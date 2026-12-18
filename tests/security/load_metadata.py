"""Fast test loader: document METADATA only (+ one chunk holding the title), no file reading, OCR or embeddings.

Lets the permission tests run in seconds on a fresh database, without the AI team's full ingestion:
    python tests/security/load_metadata.py data/cavt_dummy/documents.jsonl --db postgresql://cavt:cavt@localhost:5432/cavt
Use the real ingestion (ai-service/ingest) for the demo. Rows that already exist are left as they are.
"""
import argparse
import json

import psycopg

COLUMNS = ["id", "source", "external_ref", "title", "lang", "department", "folder_path", "doc_type", "status",
           "version_group", "version_label", "supersedes_id", "doc_date", "classification_level", "classification",
           "owner", "tags", "uploaded_by", "correspondent", "direction", "reply_status", "due_date"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("jsonl")
    ap.add_argument("--db", default="postgresql://cavt:cavt@localhost:5432/cavt")
    a = ap.parse_args()
    recs = [json.loads(l) for l in open(a.jsonl, encoding="utf-8") if l.strip()]
    with psycopg.connect(a.db) as conn:
        for r in recs:
            cols = [c for c in COLUMNS if c in r]
            cur = conn.execute(f"INSERT INTO documents ({', '.join(cols)}) VALUES ({', '.join(['%s'] * len(cols))}) "
                               "ON CONFLICT (id) DO NOTHING", [r[c] for c in cols])
            if cur.rowcount:
                conn.execute("INSERT INTO chunks (document_id, chunk_index, page, text, lang) VALUES (%s, 0, 1, %s, %s)",
                             [r["id"], r.get("text") or r["title"], r.get("lang")])
    print(f"{len(recs)} documents loaded (metadata only)")


if __name__ == "__main__":
    main()
