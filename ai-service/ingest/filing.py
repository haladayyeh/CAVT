# ai-service/ingest/filing.py
"""Suggest where a new document belongs (task R7). Nothing is ever moved.

For every document in pending_review:
  1. find the 5 most similar approved documents and take the most common folder,
     department, level and owner;
  2. a rule from the classification guide D77 (filing_rules.json) wins over that;
  3. write one row in pending_requests (action = 'classify', proposed_* columns of
     app/schema.sql), made for the person who uploaded the file (or the admin).
The reason never names the similar documents: the person who uploaded the file may
not be allowed to see them.
"""
from __future__ import annotations

import argparse
import json
import math
import posixpath
import sys
from collections import Counter
from pathlib import Path

from .index import DEFAULT_DATASET, connect, db_path_for, unpack
from .textnorm import basic_normalize

RULES_FILE = Path(__file__).with_name("filing_rules.json")
NEIGHBOURS = 5
FIELDS = ("folder", "department", "level", "owner")
NOT_APPROVED = ("draft", "cancelled", "superseded", "obsolete", "مسوده", "ملغي", "ملغاه",
                "غير مؤكد")


def load_rules(path: str | Path = RULES_FILE) -> list[dict]:
    path = Path(path)
    if not path.is_file():
        return []
    return json.loads(path.read_text(encoding="utf-8")).get("rules", [])


def _document_vectors(db) -> dict[str, list[float]]:
    """One vector per document: the average of its chunk vectors, length 1."""
    sums: dict[str, list[float]] = {}
    for doc_id, blob in db.execute(
            "SELECT c.doc_id, v.vec FROM chunk_vectors v JOIN chunks c ON c.id = v.chunk_id"):
        vector = unpack(blob)
        total = sums.setdefault(doc_id, [0.0] * len(vector))
        for i, value in enumerate(vector):
            total[i] += value
    return {doc_id: _unit(total) for doc_id, total in sums.items()}


def _word_vectors(db) -> dict[str, dict[str, float]]:
    """Used without embeddings: documents are compared by the words they share."""
    counts: dict[str, Counter] = {}
    for doc_id, text in db.execute("SELECT doc_id, text_norm FROM chunks"):
        counts.setdefault(doc_id, Counter()).update(w for w in text.split() if len(w) > 2)
    seen_in = Counter(word for counter in counts.values() for word in counter)
    vectors = {}
    for doc_id, counter in counts.items():
        # TF-IDF: a word that appears in almost every document says very little
        weights = {w: n * math.log(len(counts) / seen_in[w]) for w, n in counter.items()}
        length = math.sqrt(sum(x * x for x in weights.values())) or 1.0
        vectors[doc_id] = {word: x / length for word, x in weights.items()}
    return vectors


def _unit(vector: list[float]) -> list[float]:
    length = math.sqrt(sum(x * x for x in vector)) or 1.0
    return [x / length for x in vector]


def _similarity(a, b) -> float:
    if isinstance(a, dict):
        return sum(value * b.get(word, 0.0) for word, value in a.items())
    return sum(x * y for x, y in zip(a, b))


def _most_common(neighbours: list[tuple[float, dict]], field: str) -> tuple[str, int]:
    """(value, how many neighbours have it); ties go to the more similar ones."""
    totals: dict[str, list[float]] = {}
    for score, doc in neighbours:
        if doc[field] not in (None, ""):
            entry = totals.setdefault(doc[field], [0, 0.0])
            entry[0] += 1
            entry[1] += score
    if not totals:
        return "", 0
    value = max(totals, key=lambda v: (totals[v][0], totals[v][1]))
    return value, int(totals[value][0])


def _matching_rule(text: str, rules: list[dict]) -> dict | None:
    normalized = basic_normalize(text)
    best, best_count = None, 0
    for rule in rules:
        count = sum(basic_normalize(k) in normalized for k in rule.get("keywords", []))
        if count >= max(1, rule.get("min_matches", 1)) and count > best_count:
            best, best_count = rule, count
    return best


def _requester(db, uploaded_by: str | None) -> str | None:
    """Who the request is made for: the uploader, else the first admin, else anybody."""
    if uploaded_by:
        return uploaded_by
    for sql in ("SELECT id FROM users WHERE role = 'أدمن' ORDER BY id LIMIT 1",
                "SELECT id FROM users ORDER BY id LIMIT 1"):
        row = db.execute(sql).fetchone()
        if row:
            return row[0]
    return None


def suggest_filing(db, rules: list[dict] | None = None) -> list[dict]:
    rules = load_rules() if rules is None else rules
    columns = ("id", "title", "review_state", "status", "department", "level", "owner",
               "file_path", "uploaded_by")
    documents = [dict(zip(columns, row)) for row in
                 db.execute(f"SELECT {', '.join(columns)} FROM documents")]
    for doc in documents:
        doc["folder"] = posixpath.dirname(doc["file_path"] or "")
    pending = [d for d in documents if d["review_state"] == "pending_review"]
    approved = [d for d in documents if d["review_state"] != "pending_review"
                and basic_normalize(d["status"] or "") not in NOT_APPROVED]
    vectors = _document_vectors(db)
    if not all(d["id"] in vectors for d in pending):
        vectors = _word_vectors(db)

    db.execute("DELETE FROM pending_requests WHERE action = 'classify' AND status = 'pending'")
    suggestions = []
    for doc in pending:
        if doc["id"] not in vectors:
            continue  # nothing was read from it
        neighbours = sorted(((_similarity(vectors[doc["id"]], vectors[other["id"]]), other)
                             for other in approved if other["id"] in vectors),
                            key=lambda pair: -pair[0])[:NEIGHBOURS]
        neighbours = [pair for pair in neighbours if pair[0] > 0.02]  # unrelated ones
        suggestion = {field: _most_common(neighbours, field)[0] for field in FIELDS}
        agree = _most_common(neighbours, "folder")[1]
        reason = f"{agree} من أقرب {len(neighbours)} وثائق معتمدة موجودة بهذا المجلد"
        text = "\n".join([doc["title"] or ""] + [row[0] for row in db.execute(
            "SELECT text FROM pages WHERE doc_id = ? ORDER BY page", [doc["id"]])])
        rule = _matching_rule(text, rules)
        if rule:
            suggestion.update({f: rule[f] for f in FIELDS if rule.get(f) not in (None, "")})
            reason = f"قاعدة من دليل التصنيف: {rule.get('name', 'بدون اسم')}"
        requester = _requester(db, doc["uploaded_by"])
        if requester:
            level = suggestion["level"]
            db.execute(
                "INSERT INTO pending_requests (requested_by, doc_id, action, proposed_department, "
                "proposed_folder, proposed_level, proposed_owner, reason) "
                "VALUES (?, ?, 'classify', ?, ?, ?, ?, ?)",
                [requester, doc["id"], suggestion["department"] or None, suggestion["folder"] or None,
                 int(level) if str(level).isdigit() else None, suggestion["owner"] or None, reason])
        suggestions.append({"doc_id": doc["id"], **suggestion, "reason": reason})
    db.commit()
    return suggestions


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Suggest folders for pending documents")
    parser.add_argument("--dataset", default=str(DEFAULT_DATASET))
    parser.add_argument("--db")
    parser.add_argument("--rules", default=str(RULES_FILE))
    args = parser.parse_args(argv)
    db = connect(args.db or db_path_for(args.dataset))
    for s in suggest_filing(db, load_rules(args.rules)):
        print(f"{s['doc_id']} -> {s['folder']}  ({s['reason']})")
    print("suggestions only: no file was moved", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
