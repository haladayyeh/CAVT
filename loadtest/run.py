"""T6 capacity test: N users asking questions at the same time, through the real API (login + /api/chat).

    python loadtest/run.py                                    # 3 users, 120 s, http://localhost:8080
    python loadtest/run.py --users sara,hala,rana --duration 300 --api http://localhost:8080

Each user logs in with their own account (so permission filtering is part of what is measured), then asks
questions from the CAVT question set in a loop, one at a time, with a short think time between questions.
Prints p50 / p95 / max response time, errors and throughput, and writes loadtest/results.json and
loadtest/results.md (paste that table into the capacity sheet). Needs only the Python standard library.
While it runs, `docker stats` shows CPU and RAM per container: note the peak values in the sheet.
"""
import argparse
import json
import math
import random
import statistics
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
FALLBACK_QUESTIONS = [
    "ما هو أحدث إجراء معتمد للمشتريات؟", "What is the latest approved procurement procedure?",
    "شو اتفقنا مع الشريك X؟", "What was agreed with Partner X?",
    "وين لازم أحفظ تقرير تدريب؟", "Which correspondence needs follow-up?",
    "قديش صلاحية رئيس القسم بالشراء؟", "exam schedule first semester",
]


def post(api, path, body, token=None, timeout=180):
    req = urllib.request.Request(api + path, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json",
                                          **({"Authorization": f"Bearer {token}"} if token else {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, json.loads(r.read() or b"null"), r.headers.get("X-Response-Time-Ms")


def pct(values, p):
    s = sorted(values)                                   # nearest-rank percentile
    return s[max(0, math.ceil(p * len(s)) - 1)] if s else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default="http://localhost:8080")
    ap.add_argument("--users", default="sara,hala,rana", help="comma-separated usernames (password demo123)")
    ap.add_argument("--duration", type=int, default=120, help="seconds")
    ap.add_argument("--think", type=float, default=1.0, help="seconds between two questions of one user")
    ap.add_argument("--questions", default=str(HERE.parent / "eval" / "questions_cavt.jsonl"))
    a = ap.parse_args()

    try:
        questions = [json.loads(l)["question"] for l in open(a.questions, encoding="utf-8") if l.strip()]
    except OSError:
        questions = FALLBACK_QUESTIONS
    users = [u.strip() for u in a.users.split(",") if u.strip()]
    tokens = {u: post(a.api, "/api/auth/login", {"username": u, "password": "demo123"})[1]["token"] for u in users}

    results, lock = [], threading.Lock()
    start = time.perf_counter()
    stop_at = start + a.duration

    def worker(user):
        rnd = random.Random(user)
        while time.perf_counter() < stop_at:
            q = rnd.choice(questions)
            t0 = time.perf_counter()
            try:
                status, body, server_ms = post(a.api, "/api/chat", {"message": q, "history": []}, tokens[user])
                ok, err = status == 200, ""
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                ok, err, server_ms = False, str(getattr(e, "code", "") or e)[:80], None
            ms = (time.perf_counter() - t0) * 1000
            with lock:
                results.append({"user": user, "ms": round(ms), "serverMs": int(server_ms) if server_ms else None,
                                "ok": ok, "error": err, "at": round(t0 - start, 1)})
            time.sleep(a.think)

    threads = [threading.Thread(target=worker, args=(u,)) for u in users]
    print(f"{len(users)} users ({', '.join(users)}) asking for {a.duration} s against {a.api} ...")
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    elapsed = time.perf_counter() - start

    ok = [r["ms"] for r in results if r["ok"]]
    summary = {
        "date": datetime.now(timezone.utc).isoformat(timespec="seconds"), "api": a.api, "users": users,
        "durationS": round(elapsed), "requests": len(results), "errors": sum(not r["ok"] for r in results),
        "p50Ms": pct(ok, 0.50), "p95Ms": pct(ok, 0.95), "maxMs": max(ok) if ok else None,
        "meanMs": round(statistics.mean(ok)) if ok else None,
        "throughputPerMin": round(len(ok) / elapsed * 60, 1),
        "perUser": {u: {"requests": sum(r["user"] == u for r in results),
                        "p95Ms": pct([r["ms"] for r in results if r["user"] == u and r["ok"]], 0.95)} for u in users},
    }
    (HERE / "results.json").write_text(json.dumps({"summary": summary, "requests": results}, indent=2, ensure_ascii=False))
    sec = lambda ms: "–" if ms is None else f"{ms / 1000:.2f} s"
    md = [
        f"# Capacity test: {len(users)} concurrent users", "",
        f"Run {summary['date']} against `{a.api}`, {summary['durationS']} s, users: {', '.join(users)}.", "",
        "| Requests | Errors | p50 | p95 | Max | Answers / min |", "|---|---|---|---|---|---|",
        f"| {summary['requests']} | {summary['errors']} | {sec(summary['p50Ms'])} | {sec(summary['p95Ms'])} | "
        f"{sec(summary['maxMs'])} | {summary['throughputPerMin']} |", "",
        "| User | Requests | p95 |", "|---|---|---|",
        *[f"| {u} | {v['requests']} | {sec(v['p95Ms'])} |" for u, v in summary["perUser"].items()], "",
        "Machine (fill in): CPU model and cores, RAM, LLM model and provider, peak CPU % and RAM from `docker stats`.",
    ]
    (HERE / "results.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md[4:7]))
    print(f"-> {HERE / 'results.md'}")


if __name__ == "__main__":
    main()
