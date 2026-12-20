"""Follow chosen questions through the search, step by step. Runs INSIDE the ai container, with a dataset loaded:

    docker compose run --rm -v "D:\\CAVT\\eval:/app/eval" -v "D:\\CAVT\\ai-service\\tools:/app/tools:ro" ai python -m tools.trace eval/questions_cavt_hard.jsonl CAVT-Q02 CAVT-Q03

For each question: the 20 results of the search as its user (title, status, the text as stored), the order after
the reranker (as the agent uses it), where the expected documents are, and what the two conflict checks say on the
8 results the agent keeps. Reads no answer key: only the eval file.
"""
import json
import sys

import httpx

from app import config, embeddings, levels, rerank
from app.dialect import expand


def main(path: str, *ids: str, password: str = "demo123"):
    qs = {json.loads(l)["id"]: json.loads(l) for l in open(path, encoding="utf-8") if l.strip()}
    with httpx.Client(base_url=config.API_BASE_URL, timeout=120) as c:
        for qid in ids:
            q = qs[qid]
            token = c.post("/api/auth/login", json={"username": q["user"], "password": password}).json()["token"]
            qv = embeddings.embed([q["question"]])[0]
            pool = c.post("/internal/search", json={"query": expand(q["question"]), "embedding": qv,
                                                    "topK": config.SEARCH_POOL},
                          headers={"Authorization": f"Bearer {token}", "X-Internal-Key": config.INTERNAL_KEY}).json()
            expect = set(q.get("expect_docs") or [])
            print(f"\n######## {qid} ({q['user']}): {q['question']}   expected flags: {q.get('expect_flags')}")
            hits = rerank.order(q["question"], pool)[:config.SEARCH_KEEP]
            for name, order in (("search (20)", pool), ("agent keeps (8)", hits)):
                print(f"-- {name}")
                for i, h in enumerate(order, 1):
                    mark = "*" if h["documentId"] in expect else " "
                    text = " ".join(levels._CHUNK_HEADER.sub("", h.get("text") or "").split())
                    print(f"{mark}{i:2} {h.get('status', ''):10} {h['title'][:45]:45} | {text[:110]}")
            print("-- conflict: same numbers:", levels.detect_conflict(q["question"], hits),
                  "| reported:", levels.detect_reported_conflict(hits),
                  "| reported, on the search order:", levels.detect_reported_conflict(pool))


if __name__ == "__main__":
    main(*sys.argv[1:])
