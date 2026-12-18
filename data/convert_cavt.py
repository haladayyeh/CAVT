"""Convert a CAVT dummy dataset (manifest.csv + Word/PDF files) into the ingestion format (documents.jsonl).

Usage (from the repo root):
    python data/convert_cavt.py CAVT_Dummy_Dataset data/cavt_dummy
    python data/convert_cavt.py CAVT_Hard_Set      data/cavt_hard
    python data/convert_cavt.py ... --questions eval/questions_cavt.jsonl     (also converts the eval questions)

Output: <out>/documents.jsonl (format: docs/data-format.md) + <out>/id_map.csv (D01 <-> UUID).
Never reads _answer_key/ to build documents. It reads _answer_key/search_queries.csv only with --questions.

PERMISSIONS: the API now applies the dataset's own rules (backend/Cavt.Api/Security/AccessPolicy.cs) from
classification_level (0-3, empty = not classified) + department + status, and the 8 users of users.csv are the
API's login users (sara, ahmad, laith, hala, omar, dima, rana, noor; password demo123).
"classification" is kept as a display label only.
"""
import argparse
import csv
import json
import uuid
from pathlib import Path

NS = uuid.uuid5(uuid.NAMESPACE_URL, "cavt-hackathon-dummy-data")
STATUS = {"معتمد": "approved", "مسودة": "draft", "مُلغى": "superseded", "غير مؤكد": "unknown", "": "unknown"}
DIRECTION = {"وارد": "incoming", "صادر": "outgoing"}
DOC_TYPE = {"correspondence": "letter", "minutes": "minutes", "policy/procedure": "procedure",
            "report": "report", "form/template": "form", "guide": "guide"}
# Our 8 test users (users.csv) = the API's login users: (username, role, English department).
USERS = {"U1": ("sara", "employee", "HR"), "U2": ("ahmad", "manager", "HR"), "U3": ("laith", "employee", "Finance"),
         "U4": ("hala", "manager", "Procurement"), "U5": ("omar", "student", None), "U6": ("dima", "admin", None),
         "U7": ("rana", "employee", "Training"), "U8": ("noor", "employee", "Programs")}
USER_MAP = {k: v[0] for k, v in USERS.items()}


def doc_uuid(doc_id: str) -> str:
    return str(uuid.uuid5(NS, doc_id))


def level_of(r: dict) -> int | None:
    return int(r["classification_level"]) if r["classification_level"] != "" else None


def label(level: int | None) -> str:
    return "public" if level == 0 else "restricted" if level in (2, 3) else "internal"


def can_read(user_id: str, rec: dict) -> bool:
    """Same rule as backend/Cavt.Api/Security/AccessPolicy.cs."""
    _, role, dept = USERS[user_id]
    level, doc_dept = rec.get("classification_level"), rec.get("department")
    if role == "admin":
        return True
    if level is None or doc_dept is None:
        return False
    if rec.get("status") == "draft" and dept != doc_dept:
        return False
    staff, same = role in ("manager", "employee"), dept is not None and dept == doc_dept
    return (level == 0 or (level == 1 and staff) or (level == 2 and staff and same)
            or (level == 3 and role == "manager" and same))


def convert(dataset: Path, out: Path) -> dict[str, dict]:
    rows = list(csv.DictReader(open(dataset / "manifest.csv", encoding="utf-8-sig")))
    by_id = {r["id"]: r for r in rows}
    ref_to_id = {r["ref_no"]: r["id"] for r in rows if r["ref_no"]}
    replied = {ref_to_id[r["in_reply_to"]] for r in rows if r["in_reply_to"] in ref_to_id}

    # version groups = chains of "supersedes"
    root = {}
    def find(i):
        while by_id[i]["supersedes"] and by_id[i]["supersedes"] in by_id:
            i = by_id[i]["supersedes"]
        return i
    for r in rows:
        if r["supersedes"] or any(x["supersedes"] == r["id"] for x in rows):
            root[r["id"]] = find(r["id"])

    # superseded documents first, so supersedes_id always points to an existing row
    order, done = [], set()
    def visit(i):
        if i in done:
            return
        if by_id[i]["supersedes"] in by_id:
            visit(by_id[i]["supersedes"])
        done.add(i); order.append(i)
    for r in rows:
        visit(r["id"])

    out.mkdir(parents=True, exist_ok=True)
    rel_base = Path("..") / ".." / dataset.name if out.parent.name == "data" else dataset.resolve()
    records, info = [], {}
    for i in order:
        r = by_id[i]
        level = level_of(r)
        rec = {
            "id": doc_uuid(i), "source": "diwan" if r["source_system"] == "DIWAN" else "folder",
            "external_ref": r["ref_no"] or r["file_path"], "title": r["title"], "lang": r["language"],
            "department": r["department_en"] or None, "folder_path": "/" + r["folder"],
            "doc_type": "minutes" if r["direction"] == "محضر" else
                        "circular" if r["direction"] == "تعميم" else DOC_TYPE.get(r["doc_type"], "document"),
            "status": STATUS[r["status"]], "classification_level": level, "classification": label(level),
            "file": (rel_base / r["file_path"]).as_posix(),
        }
        if r["owner"]:
            rec["owner"] = r["owner"]
        if r["tags"]:
            rec["tags"] = [t.strip() for t in r["tags"].split(";") if t.strip()]
        if r["uploaded_by"]:
            rec["uploaded_by"] = USER_MAP.get(r["uploaded_by"], r["uploaded_by"])
        if r["version"]:
            rec["version_label"] = f"v{r['version']}"
        if i in root:
            rec["version_group"] = f"cavt-{root[i]}"
        if r["supersedes"] in by_id:
            rec["supersedes_id"] = doc_uuid(r["supersedes"])
        if r["doc_date"]:
            rec["doc_date"] = r["doc_date"]
        if r["counterparty"]:
            rec["correspondent"] = r["counterparty"]
        if r["direction"] in DIRECTION:
            rec["direction"] = DIRECTION[r["direction"]]
            # Only facts the DIWAN system itself would know: a recorded reply. Everything else stays unknown (null);
            # the AI's follow-up detection (ingest) decides pending / not_required from the letter text.
            if i in replied:
                rec["reply_status"] = "replied"
        records.append(rec)
        info[i] = rec

    with open(out / "documents.jsonl", "w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    with open(out / "id_map.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f); w.writerow(["doc_id", "uuid", "title", "classification_level", "department"])
        for i in order:
            w.writerow([i, info[i]["id"], info[i]["title"], info[i]["classification_level"], info[i]["department"] or ""])
    print(f"{len(records)} documents -> {out / 'documents.jsonl'}")
    return info


def convert_questions(dataset: Path, info: dict[str, dict], out_file: Path):
    """Our search_queries.csv -> eval questions in the API's format (expectations checked against the API's access rule)."""
    rows = list(csv.DictReader(open(dataset / "_answer_key" / "search_queries.csv", encoding="utf-8-sig")))
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with open(out_file, "w", encoding="utf-8") as f:
        for q in rows:
            user = USER_MAP[q["user"]]
            targets = [d for d in (q["expected_docs"] + ";" + q["must_not_show"]).split(";") if d in info]
            ok = [d for d in targets if can_read(q["user"], info[d])]
            no = [d for d in targets if d not in ok]
            flags = ["conflict"] if q["id"] in ("Q02", "Q03") and len(ok) > 1 else []
            f.write(json.dumps({
                "id": f"CAVT-{q['id']}", "test": q["query_type"], "user": user, "question": q["query"],
                "expect_docs": [info[d]["id"] for d in ok], "forbid_docs": [info[d]["id"] for d in no],
                "expect_flags": flags if ok else ["no_evidence"],
                "note": f"our user {q['user']}; docs {','.join(ok) or '-'} allowed, {','.join(no) or '-'} forbidden",
            }, ensure_ascii=False) + "\n")
    print(f"{len(rows)} questions -> {out_file}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset"); ap.add_argument("out")
    ap.add_argument("--questions", help="also write eval questions to this .jsonl")
    a = ap.parse_args()
    info = convert(Path(a.dataset), Path(a.out))
    if a.questions:
        convert_questions(Path(a.dataset), info, Path(a.questions))
