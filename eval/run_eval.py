"""Run the evaluation set against the running system (docker compose up).

    python eval/run_eval.py                                   # eval/questions.jsonl
    python eval/run_eval.py eval/questions_cavt.jsonl         # our dummy dataset (ingest data/cavt_dummy first)
    python eval/run_eval.py eval/questions_cavt_hard.jsonl --api http://localhost:8080

For each question: log in as the user (password demo123), ask, then check
  - LEAK  : a forbid_docs document was cited          -> security failure, exit code 2
  - MISS  : none of expect_docs was cited (when there are some)
  - FLAGS : an expected flag is missing
and print the response time. Writes eval/results.csv (the "standard test results" deliverable).
Needs only httpx (pip install httpx).
"""
import argparse
import csv
import json
import statistics
import sys
import time
from pathlib import Path

import httpx


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("questions", nargs="?", default=str(Path(__file__).with_name("questions.jsonl")))
    ap.add_argument("--api", default="http://localhost:8080")
    ap.add_argument("--password", default="demo123")
    a = ap.parse_args()

    qs = [json.loads(l) for l in open(a.questions, encoding="utf-8") if l.strip()]
    tokens, rows, times = {}, [], []
    leaks = misses = flag_misses = 0
    with httpx.Client(base_url=a.api, timeout=180) as c:
        for q in qs:
            u = q["user"]
            if u not in tokens:
                r = c.post("/api/auth/login", json={"username": u, "password": a.password})
                r.raise_for_status()
                tokens[u] = r.json()["token"]
            t0 = time.perf_counter()
            try:   # one stuck answer must not stop the whole run: it is counted, as a miss, and shown
                r = c.post("/api/chat", json={"message": q["question"], "history": []},
                           headers={"Authorization": f"Bearer {tokens[u]}"})
                res = r.json() if r.status_code == 200 else {"answer": f"HTTP {r.status_code}", "citations": [],
                                                             "flags": []}
            except httpx.HTTPError as error:
                res = {"answer": f"ERROR {type(error).__name__}", "citations": [], "flags": []}
            ms = (time.perf_counter() - t0) * 1000
            times.append(ms)
            cited = {x["documentId"] for x in res.get("citations", [])}
            flags = set(res.get("flags", []))
            leak = cited & set(q.get("forbid_docs", []))
            expect = set(q.get("expect_docs", []))
            miss = bool(expect) and not (cited & expect)
            missing_flags = set(q.get("expect_flags", [])) - flags
            leaks += bool(leak); misses += miss; flag_misses += bool(missing_flags)
            status = "LEAK" if leak else "MISS" if miss else "FLAGS" if missing_flags else "PASS"
            print(f"{status:5} {q['id']:14} {u:12} {ms:7.0f} ms  {q['question'][:50]}")
            rows.append({"id": q["id"], "test": q.get("test"), "user": u, "status": status, "ms": round(ms),
                         "question": q["question"], "flags": " ".join(sorted(flags)),
                         "missing_flags": " ".join(sorted(missing_flags)), "leaked": " ".join(sorted(leak)),
                         "answer": res.get("answer", "")[:300]})

    out = Path(__file__).with_name("results.csv")
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    n = len(qs)
    p95 = sorted(times)[max(0, int(0.95 * n) - 1)]
    print(f"\n{n} questions | pass {sum(r['status'] == 'PASS' for r in rows)} | miss {misses} | "
          f"missing flags {flag_misses} | LEAKS {leaks}")
    print(f"time: median {statistics.median(times):.0f} ms, p95 {p95:.0f} ms  -> {out}")
    sys.exit(2 if leaks else 0)


if __name__ == "__main__":
    main()
