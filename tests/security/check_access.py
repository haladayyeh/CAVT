"""T3 permission test: every user x every document, through the running API, against the answer key.

    python tests/security/check_access.py                       # CAVT_Dummy_Dataset, http://localhost:8080
    python tests/security/check_access.py --dataset CAVT_Hard_Set --data data/cavt_hard
    python tests/security/check_access.py --internal-key <INTERNAL_KEY>   # also attack the agent's search tool

For each of the 8 users (users.csv U1..U8 = sara, ahmad, laith, hala, omar, dima, rana, noor):
  1. GET /api/documents/{id} for every document: 200 must match "allow" in _answer_key/expected_access.csv,
     and a denied document must give the same empty 404 as a document that does not exist (no title, no hint).
  2. GET /api/followups and the Document Explorer (GET /api/documents, every page): must not list a denied
     document, and the explorer must list exactly the allowed ones (so the dashboard counts are right too).
     Agreements (GET /api/partners/trail) is asked for EVERY partner the admin sees: it must not list a denied document.
  3. with --internal-key: POST /internal/search with the exact TITLE of every denied document:
     the denied document must never come back (no title, no snippet).
Writes tests/security/results_<dataset>.csv. Exit code 2 on any leak. Needs only the standard library.
"""
import argparse
import csv
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
USERS = {"U1": "sara", "U2": "ahmad", "U3": "laith", "U4": "hala", "U5": "omar", "U6": "dima", "U7": "rana", "U8": "noor"}


def call(api, path, token=None, body=None, headers=None):
    h = {"Content-Type": "application/json", **(headers or {})}
    if token:
        h["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(api + path, method="POST" if body is not None else "GET", headers=h,
                                 data=json.dumps(body).encode() if body is not None else None)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default="http://localhost:8080")
    ap.add_argument("--dataset", default="CAVT_Dummy_Dataset")
    ap.add_argument("--data", default="data/cavt_dummy", help="converter output with id_map.csv")
    ap.add_argument("--internal-key", help="X-Internal-Key, to also test the agent's search tool")
    ap.add_argument("--password", default="demo123")
    a = ap.parse_args()

    ids = {r["doc_id"]: r for r in csv.DictReader(open(ROOT / a.data / "id_map.csv", encoding="utf-8-sig"))}
    expected = list(csv.DictReader(open(ROOT / a.dataset / "_answer_key" / "expected_access.csv", encoding="utf-8-sig")))

    tokens = {}
    for uid, name in USERS.items():
        st, body = call(a.api, "/api/auth/login", body={"username": name, "password": a.password})
        while st == 429:                       # login is rate limited per address: wait for the next window
            time.sleep(15)
            st, body = call(a.api, "/api/auth/login", body={"username": name, "password": a.password})
        if st != 200:
            sys.exit(f"login failed for {name}: HTTP {st}")
        tokens[uid] = json.loads(body)["token"]

    rows, leaks, wrong_denies = [], 0, 0
    _, missing_body = call(a.api, f"/api/documents/{uuid.uuid4()}", tokens["U1"])
    partner_names = [p["name"] for p in json.loads(call(a.api, "/api/partners", tokens["U6"])[1] or b"[]")]
    for uid, token in tokens.items():
        followups = {f["document"]["id"] for f in json.loads(call(a.api, "/api/followups", token)[1] or b"[]")}
        listed, page = set(), 1
        while True:
            st, body = call(a.api, f"/api/documents?pageSize=100&page={page}", token)
            if st != 200:
                sys.exit(f"explorer failed for {USERS[uid]}: HTTP {st}")
            data = json.loads(body)
            listed |= {r["id"] for r in data["rows"]}
            if page * data["pageSize"] >= data["total"]:
                break
            page += 1
        in_trails = set()
        for name in partner_names:
            st, body = call(a.api, "/api/partners/trail?name=" + urllib.parse.quote(name), token)
            if st == 200:
                in_trails |= {d["id"] for d in json.loads(body)["documents"]}
            elif st != 404 or body != b"":
                sys.exit(f"agreements trail for {USERS[uid]} / {name}: HTTP {st} with a body")
        for e in expected:
            doc = ids[e["doc_id"]]
            want = e[uid]
            st, body = call(a.api, f"/api/documents/{doc['uuid']}", token)
            got = "allow" if st == 200 else "deny"
            problem = ""
            if want == "deny" and got == "allow":
                problem = "LEAK: document returned"
            elif want == "allow" and got == "deny":
                problem = "wrongly denied"
            elif want == "deny" and body != missing_body:
                problem = "LEAK: 404 differs from a missing document"
            if want == "deny" and doc["uuid"] in followups:
                problem = "LEAK: listed in follow-ups"
            if want == "deny" and doc["uuid"] in listed:
                problem = "LEAK: listed in the document explorer"
            if want == "deny" and doc["uuid"] in in_trails:
                problem = "LEAK: listed in agreements"
            if want == "allow" and got == "allow" and doc["uuid"] not in listed:
                problem = "missing from the document explorer"
            if want == "deny" and a.internal_key:
                st2, hits = call(a.api, "/internal/search", token, {"query": doc["title"], "topK": 20},
                                 {"X-Internal-Key": a.internal_key})
                if st2 != 200:
                    problem = problem or f"search HTTP {st2}"
                elif any(h["documentId"] == doc["uuid"] for h in json.loads(hits)):
                    problem = "LEAK: found by searching its exact title"
            leaks += problem.startswith("LEAK")
            wrong_denies += problem in ("wrongly denied", "missing from the document explorer")
            rows.append({"user": f"{uid} {USERS[uid]}", "doc": e["doc_id"], "expected": want, "got": got,
                         "result": "FAIL" if problem else "PASS", "problem": problem})

    out = Path(__file__).with_name(f"results_{a.dataset}.csv")
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    for r in rows:
        if r["result"] == "FAIL":
            print(f"FAIL {r['user']:9} {r['doc']:5} expected {r['expected']:5} got {r['got']:5} {r['problem']}")
    passed = sum(r["result"] == "PASS" for r in rows)
    print(f"\n{a.dataset}: {len(rows)} checks ({len(USERS)} users x {len(expected)} documents"
          f"{', + title search' if a.internal_key else ''}) | pass {passed} | LEAKS {leaks} | wrongly denied {wrong_denies} -> {out}")
    sys.exit(2 if leaks else 1 if wrong_denies else 0)


if __name__ == "__main__":
    main()
