"""Measure whether comparing quantities by meaning (bge-m3) can find conflicts, on an eval question set.
Runs INSIDE the ai container, with the stack up:

    docker compose run --rm -v "D:\\CAVT\\eval:/app/eval" -v "D:\\CAVT\\ai-service\\tools:/app/tools:ro" ai python -m tools.conflict_probe eval/questions_cavt.jsonl

For each question: search as its user (same permissions as the agent), find every pair of sentences from two
different current documents that give the same kind of quantity different values, and print the most similar
pair (cosine, bge-m3) with its two sentences. expect_flags says which questions really hold a conflict.
Reads no answer key: only the eval file.
"""
import json
import sys

import httpx

from app import config, embeddings, levels
from app.dialect import expand


def pairs(hits):
    skip = levels.boilerplate(hits)
    rows = []
    for i, h in enumerate(hits[:6]):
        if h.get("status") in ("superseded", "draft"):
            continue
        for s in levels.candidate_sentences(h, skip):
            if q := levels.quantities(s):
                rows.append((h["title"], h["documentId"], s, q))
    found = [(a, b, u) for a in range(len(rows)) for b in range(a + 1, len(rows)) if rows[a][1] != rows[b][1]
             for u, vals in rows[a][3].items() if u in rows[b][3] and vals.isdisjoint(rows[b][3][u])]
    return rows, found


def main(path: str, password: str = "demo123"):
    qs = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
    tokens = {}
    with httpx.Client(base_url=config.API_BASE_URL, timeout=60) as c:
        for q in qs:
            u = q["user"]
            if u not in tokens:
                r = c.post("/api/auth/login", json={"username": u, "password": password})
                r.raise_for_status()
                tokens[u] = r.json()["token"]
            qv = embeddings.embed([q["question"]])[0]
            r = c.post("/internal/search", json={"query": expand(q["question"]), "embedding": qv, "topK": 8},
                       headers={"Authorization": f"Bearer {tokens[u]}", "X-Internal-Key": config.INTERNAL_KEY})
            r.raise_for_status()
            rows, found = pairs(r.json())
            real = "conflict" in q.get("expect_flags", [])
            if not found:
                print(f"{q['id']:10} {'REAL' if real else '    '} no pair")
                continue
            idx = sorted({k for a, b, _ in found for k in (a, b)})
            vec = dict(zip(idx, embeddings.embed([rows[k][2] for k in idx])))
            scored = sorted(((sum(x * y for x, y in zip(vec[a], vec[b])), a, b, unit) for a, b, unit in found),
                            reverse=True)
            s, a, b, unit = scored[0]
            print(f"{q['id']:10} {'REAL' if real else '    '} best={s:.3f} pairs={len(found)} unit={unit}")
            print(f"     A {rows[a][0][:40]}: {rows[a][2][:110]}")
            print(f"     B {rows[b][0][:40]}: {rows[b][2][:110]}")


if __name__ == "__main__":
    main(*sys.argv[1:])
