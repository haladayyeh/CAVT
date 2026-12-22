"""Where should the line be for quoting a sentence without the LLM? Runs INSIDE the ai container, stack up:

    docker compose run --rm -v "D:\\CAVT\\eval:/app/eval" -v "D:\\CAVT\\ai-service\\tools:/app/tools:ro" ai python -m tools.quote_probe eval/questions_cavt.jsonl

For each question, as its user, exactly the agent's search (app/search.py) and level choice; when the agent would
QUOTE (level 1), the cosine similarity question <-> quoted sentence (bge-m3) and whether the quote is right:
its document is an expected document (a question expecting "no information" has no right quote).
Prints the quotes sorted by similarity: the line goes between the wrong ones and the right ones.
Writes eval/quote_probe.csv. No LLM, no answer key: only the eval file.
"""
import asyncio
import csv
import json
import sys

import httpx

from app import config, embeddings, levels, search
from app.api_client import ApiTools


def cos(a, b):
    return sum(x * y for x, y in zip(a, b))          # bge-m3 vectors are normalized


async def probe(q, token):
    tools = ApiTools(token)
    try:
        vec = embeddings.embed([q["question"]])[0]
        hits = (await search.find(tools, q["question"], vec, config.SEARCH_POOL))[:config.SEARCH_KEEP]
    finally:
        await tools.aclose()
    top = embeddings.embed([hits[0]["text"]])[0] if hits else None
    level, reason = levels.choose_level(q["question"], hits, True,
                                        lambda: None if top is None else cos(vec, top))
    row = {"id": q["id"], "user": q["user"], "level": level, "reason": reason, "similarity": "", "right": "",
           "coverage": "", "sentence": "", "question": q["question"]}
    if level == 1:
        best = levels.best_sentences(q["question"], hits, k=1)
        if best:
            s = best[0]
            doc = hits[s["hit_index"]]["documentId"]
            row.update(similarity=round(cos(vec, embeddings.embed([s["sentence"]])[0]), 3),
                       right=str(doc) in set(q.get("expect_docs") or []), coverage=round(s["coverage"], 2),
                       sentence=s["sentence"][:120])
    return row


def main(path: str, password: str = "demo123"):
    qs = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
    tokens, rows = {}, []
    with httpx.Client(base_url=config.API_BASE_URL, timeout=60) as c:
        for q in qs:
            if q["user"] not in tokens:
                r = c.post("/api/auth/login", json={"username": q["user"], "password": password})
                r.raise_for_status()
                tokens[q["user"]] = r.json()["token"]
            rows.append(asyncio.run(probe(q, tokens[q["user"]])))
            r = rows[-1]
            print(f"{r['id']:10} level={r['level']} {r['reason']:16} sim={r['similarity']} right={r['right']}  "
                  f"{r['sentence'][:70]}")
    quotes = sorted((r for r in rows if r["level"] == 1 and r["similarity"] != ""), key=lambda r: r["similarity"])
    print("\nquotes by similarity (the line goes between the wrong ones and the right ones):")
    for r in quotes:
        print(f"  {r['similarity']:.3f}  {'RIGHT' if r['right'] else 'WRONG'}  {r['id']}  {r['sentence'][:80]}")
    out = path.rsplit("/", 1)[0] + "/quote_probe.csv"
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print("->", out)


if __name__ == "__main__":
    main(*sys.argv[1:])
