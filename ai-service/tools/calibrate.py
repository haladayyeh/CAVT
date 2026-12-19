"""Measure the relevance gate on an eval question set. Runs INSIDE the ai container, with the stack up:

    docker compose run --rm -v "D:\\CAVT\\eval:/app/eval" ai python -m tools.calibrate eval/questions_cavt.jsonl

For each question: log in as its user, search through the API exactly like the agent does (same permissions),
then measure how close the results are to the question:
  coverage  = share of the question's words found in the best sentence (current gate, levels.py)
  sim_chunk = best cosine similarity question <-> result passage   (bge-m3)
  sim_sent  = best cosine similarity question <-> one sentence of the top 5 results
and where the expected document ranks. Writes eval/calibration.csv. Reads no answer key: only the eval file.
"""
import csv
import json
import sys
import time

import httpx

from app import config, embeddings, levels
from app.dialect import expand


def cos(a, b):
    return sum(x * y for x, y in zip(a, b))          # bge-m3 vectors are normalized


def main(path: str, password: str = "demo123"):
    qs = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
    tokens, rows = {}, []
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
            hits = r.json()
            t0 = time.perf_counter()
            skip = levels.boilerplate(hits)
            best = levels.best_sentences(q["question"], hits, k=1, skip=skip)
            hv = embeddings.embed([h["text"] for h in hits]) if hits else []
            sims = [cos(qv, v) for v in hv]
            sents = [s for h in hits[:5] for s in levels.candidate_sentences(h, skip)]
            sv = embeddings.embed(sents) if sents else []
            ssims = [cos(qv, v) for v in sv]
            ms = (time.perf_counter() - t0) * 1000
            ids = [h["documentId"] for h in hits]
            expect = q.get("expect_docs", [])
            rank = min((ids.index(d) + 1 for d in expect if d in ids), default=0)
            # would re-ranking the results by meaning help? pure similarity order, and a blend of both orders
            by_sim = sorted(range(len(hits)), key=lambda i: -sims[i])
            sim_pos = {i: p for p, i in enumerate(by_sim)}
            blend = sorted(range(len(hits)), key=lambda i: -(1 / (3 + i) + 1 / (3 + sim_pos[i])))
            def rank_in(order):
                return min((p + 1 for p, i in enumerate(order) if ids[i] in expect), default=0)
            rows.append({
                "id": q["id"], "user": u, "kind": "POS" if expect else "NOEV",
                "coverage": round(best[0]["coverage"], 2) if best else 0,
                "sim_chunk": round(max(sims), 3) if sims else 0,
                "sim_top1": round(sims[0], 3) if sims else 0,
                "sim_sent": round(max(ssims), 3) if ssims else 0,
                "expected_rank": rank, "rank_by_sim": rank_in(by_sim), "rank_blend": rank_in(blend), "hits": len(hits), "embed_ms": round(ms),
                "question": q["question"],
            })
            print(f"{q['id']:12} {rows[-1]['kind']:4} cov={rows[-1]['coverage']:.2f} "
                  f"chunk={rows[-1]['sim_chunk']:.3f} sent={rows[-1]['sim_sent']:.3f} rank={rank} sim_rank={rows[-1]['rank_by_sim']} blend={rows[-1]['rank_blend']} {ms:5.0f}ms")
    out = path.rsplit("/", 1)[0] + "/calibration.csv"
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print("->", out)


if __name__ == "__main__":
    main(*sys.argv[1:])
