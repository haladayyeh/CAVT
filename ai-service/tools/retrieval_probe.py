"""Which search order puts the document that answers where the LLM reads it? No LLM, no answer key: only the eval file.
Runs INSIDE the ai container, with the stack up and a dataset loaded:

    docker compose run --rm -v "D:\\CAVT\\eval:/app/eval" -v "D:\\CAVT\\ai-service\\tools:/app/tools:ro" ai python -m tools.retrieval_probe eval/questions_cavt.jsonl

For each question with expected documents: search as its user (same permissions as the agent, pool of 20), then
rank of the first expected document under four orders:
  agent     : the API's first 8 asked with topK 8   = the agent now (reranker off)
  api       : the API's first 8 of a pool of 20
  diverse   : levels.diversify                       (a document takes at most 2 of the first places)
  rerank    : rerank.order                           (cross-encoder, all 20)
  both      : rerank, then diversify                 (measured only)
  fused     : search order + reranker order, fused   (rerank.fuse)
  light     : reranker on the search's first 8 only, short passages (agent with RERANKER on)
"top3" counts the questions where it is in the first 3 (what the LLM reads). Writes eval/retrieval_probe.csv.
"""
import csv
import json
import sys
import time

import httpx

from app import config, embeddings, levels, rerank
from app.dialect import expand


def rank(order, expect):
    docs = list(dict.fromkeys(h["documentId"] for h in order))
    return min((docs.index(d) + 1 for d in expect if d in docs), default=0)


def main(path: str, password: str = "demo123"):
    qs = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
    tokens, rows = {}, []
    with httpx.Client(base_url=config.API_BASE_URL, timeout=120) as c:
        for q in qs:
            expect = q.get("expect_docs") or []
            if not expect:
                continue
            u = q["user"]
            if u not in tokens:
                r = c.post("/api/auth/login", json={"username": u, "password": password})
                r.raise_for_status()
                tokens[u] = r.json()["token"]
            qv = embeddings.embed([q["question"]])[0]
            r = c.post("/internal/search", json={"query": expand(q["question"]), "embedding": qv,
                                                 "topK": 20},
                       headers={"Authorization": f"Bearer {tokens[u]}", "X-Internal-Key": config.INTERNAL_KEY})
            r.raise_for_status()
            pool = r.json()
            r8 = c.post("/internal/search", json={"query": expand(q["question"]), "embedding": qv, "topK": 8},
                        headers={"Authorization": f"Bearer {tokens[u]}", "X-Internal-Key": config.INTERNAL_KEY})
            agent8 = r8.json()       # what the agent uses now (topK 8: the API's first 8 differ with topK 20)
            t0 = time.perf_counter()
            try:                     # the reranker model is not in the image by default (off on CPU)
                reranked = [h for _, h in sorted(zip(rerank.scores(q["question"], pool), pool), key=lambda p: -p[0])]
            except Exception:
                reranked = pool
            ms = (time.perf_counter() - t0) * 1000
            t0 = time.perf_counter()
            light = rerank.order(q["question"], pool)
            light_ms = (time.perf_counter() - t0) * 1000
            k, per = config.SEARCH_KEEP, config.PER_DOCUMENT
            row = {"id": q["id"], "user": u, "agent": rank(agent8, expect),
                   "api": rank(pool[:k], expect),
                   "diverse": rank(levels.diversify(pool, k, per), expect),
                   "rerank": rank(reranked[:k], expect),
                   "both": rank(levels.diversify(reranked, k, per), expect),
                   "fused": rank(rerank.fuse(pool, reranked)[:k], expect),
                   "light": rank(light[:k], expect), "light_ms": round(light_ms),
                   "rerank_ms": round(ms), "question": q["question"]}
            rows.append(row)
            print(f"{q['id']:10} agent={row['agent']} api={row['api']} diverse={row['diverse']} rerank={row['rerank']} "
                  f"both={row['both']} fused={row['fused']} light={row['light']} "
                  f"({row['rerank_ms']} ms all, {row['light_ms']} ms light)")
    for name in ("agent", "api", "diverse", "rerank", "both", "fused", "light"):
        top3 = sum(1 for r in rows if 1 <= r[name] <= 3)
        top8 = sum(1 for r in rows if 1 <= r[name] <= 8)
        print(f"{name:8} first-3: {top3}/{len(rows)}   first-8: {top8}/{len(rows)}")
    for col in ("rerank_ms", "light_ms"):
        ms = sorted(r[col] for r in rows)
        print(f"{col}: median {ms[len(ms) // 2]} ms, max {ms[-1]} ms")
    out = path.rsplit("/", 1)[0] + "/retrieval_probe.csv"
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print("->", out)


if __name__ == "__main__":
    main(*sys.argv[1:])
