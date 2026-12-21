"""Does searching by MEANING put the answering document higher? No answer, no answer key: only the eval file.
Runs INSIDE the ai container, with the stack up and a dataset loaded:

    docker compose run --rm -v "D:\\CAVT\\eval:/app/eval" -v "D:\\CAVT\\ai-service\\tools:/app/tools:ro" ai python -m tools.meaning_probe eval/questions_cavt.jsonl

For each question with expected documents, as its user (same permissions as the agent), the rank of the first
expected DOCUMENT among the first 8 passages under each order:
  now      : the API's mix, keywords = meaning (what the agent did until now)
  meaning  : meaning only (bge-m3 vector of the question)
  m2, m3   : app/search.py: meaning counts 2x / 3x the keywords
  m2_msa   : m2, the vector made from the question + the dialect dictionary's MSA words
  m2_rw    : m2, the local LLM first restates the question in MSA + English (dialect.rewrite), used for both lists
"first-3" = the document is in what the LLM reads (3 sources). Writes eval/meaning_probe.csv.
"""
import asyncio
import csv
import json
import sys
import time

import httpx

from app import config, embeddings, search
from app.dialect import expand, rewrite

KEEP = config.SEARCH_KEEP


def rank(order, expect):
    docs = list(dict.fromkeys(h["documentId"] for h in order))
    return min((docs.index(d) + 1 for d in expect if d in docs), default=0)


def main(path: str, password: str = "demo123"):
    qs = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
    tokens, rows = {}, []
    names = ("now", "meaning", "m2", "m3", "m2_msa", "m2_rw")
    with httpx.Client(base_url=config.API_BASE_URL, timeout=120) as c:
        def ask(user, query, vec, k):
            r = c.post("/internal/search", json={"query": query, "embedding": vec, "topK": k},
                       headers={"Authorization": f"Bearer {tokens[user]}", "X-Internal-Key": config.INTERNAL_KEY})
            r.raise_for_status()
            return r.json()

        for q in qs:
            expect = q.get("expect_docs") or []
            if not expect:
                continue
            u, text = q["user"], q["question"]
            if u not in tokens:
                r = c.post("/api/auth/login", json={"username": u, "password": password})
                r.raise_for_status()
                tokens[u] = r.json()["token"]
            vec = embeddings.embed([text])[0]
            kw = ask(u, expand(text), None, search.LIST_SIZE)
            mean = ask(u, search.NO_WORDS, vec, search.LIST_SIZE)
            msa_vec = embeddings.embed([expand(text)])[0]
            mean_msa = ask(u, search.NO_WORDS, msa_vec, search.LIST_SIZE)
            t0 = time.perf_counter()
            rw = asyncio.run(rewrite(text))
            rw_ms = round((time.perf_counter() - t0) * 1000)
            rw_text = f"{text} {rw}".strip()
            kw_rw = ask(u, expand(text) + " " + rw, None, search.LIST_SIZE)
            mean_rw = ask(u, search.NO_WORDS, embeddings.embed([rw_text])[0], search.LIST_SIZE)
            orders = {
                "now": ask(u, expand(text), vec, KEEP),
                "meaning": mean,
                "m2": search.fuse(kw, mean, 2),
                "m3": search.fuse(kw, mean, 3),
                "m2_msa": search.fuse(kw, mean_msa, 2),
                "m2_rw": search.fuse(kw_rw, mean_rw, 2),
            }
            row = {"id": q["id"], "user": u, **{n: rank(o[:KEEP], expect) for n, o in orders.items()},
                   "rewrite_ms": rw_ms, "question": text, "rewrite": rw}
            rows.append(row)
            print(f"{q['id']:10} " + " ".join(f"{n}={row[n]}" for n in names) + f"  ({rw_ms} ms)  {rw[:90]}")
    print("rank = position of the first expected document (0 = not in the first 8)")
    for n in names:
        top3 = sum(1 for r in rows if 1 <= r[n] <= 3)
        top8 = sum(1 for r in rows if 1 <= r[n] <= 8)
        print(f"{n:8} first-3: {top3}/{len(rows)}   first-8: {top8}/{len(rows)}")
    ms = sorted(r["rewrite_ms"] for r in rows)
    print(f"rewrite: median {ms[len(ms) // 2]} ms, max {ms[-1]} ms")
    out = path.rsplit("/", 1)[0] + "/meaning_probe.csv"
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print("->", out)


if __name__ == "__main__":
    main(*sys.argv[1:])
