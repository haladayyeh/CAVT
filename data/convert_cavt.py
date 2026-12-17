"""Convert a CAVT dummy dataset (manifest.csv + Word/PDF files) into the ingestion format (documents.jsonl).

Usage (from the repo root):
    python data/convert_cavt.py CAVT_Dummy_Dataset data/cavt_dummy
    python data/convert_cavt.py CAVT_Hard_Set      data/cavt_hard
    python data/convert_cavt.py ... --questions eval/questions_cavt.jsonl     (also converts the eval questions)

Output: <out>/documents.jsonl (format: docs/data-format.md) + <out>/id_map.csv (D01 <-> UUID).
Never reads _answer_key/ to build documents. It reads _answer_key/search_queries.csv only with --questions.

PERMISSIONS (interim mapping, see docs/ai-team.md "Open questions"):
the API has roles only (admin, records_officer, procurement, hr, training, staff), no manager/student level yet.
  level 0 public      -> classification public
  level 1 internal    -> internal, all staff roles (draft: owning department role only)
  level 2 confidential-> restricted, owning department role only
  level 3 restricted  -> restricted, admin only   (strictest until a "manager" level exists in the API)
  unclassified (new uploads) -> internal, admin only
"""
import argparse
import csv
import json
import uuid
from pathlib import Path

NS = uuid.uuid5(uuid.NAMESPACE_URL, "cavt-hackathon-dummy-data")
STAFF_ROLES = ["records_officer", "procurement", "hr", "training", "staff"]
DEPT_ROLE = {"المشتريات": "procurement", "الموارد البشرية": "hr", "التدريب": "training"}
STATUS = {"معتمد": "approved", "مسودة": "draft", "مُلغى": "superseded", "غير مؤكد": "unknown", "": "unknown"}
DIRECTION = {"وارد": "incoming", "صادر": "outgoing"}
DOC_TYPE = {"correspondence": "letter", "minutes": "minutes", "policy/procedure": "procedure",
            "report": "report", "form/template": "form", "guide": "guide"}
# Our 8 test users -> the API's demo users (password demo123). No manager/student role in the API yet.
USER_MAP = {"U1": "hr", "U2": "hr", "U3": "staff", "U4": "procurement", "U5": "staff",
            "U6": "admin", "U7": "training", "U8": "staff"}


def doc_uuid(doc_id: str) -> str:
    return str(uuid.uuid5(NS, doc_id))


def permissions(r: dict) -> tuple[str, list[str]]:
    level, dept_role = r["classification_level"], DEPT_ROLE.get(r["department"])
    if level == "":                                  # new upload, not classified yet
        return "internal", []
    level, draft = int(level), r["status"] == "مسودة"
    if level == 0:
        return "public", []
    if level == 1:
        return "internal", ([dept_role] if dept_role else []) if draft else STAFF_ROLES
    if level == 2:
        return "restricted", [dept_role] if dept_role else []
    return "restricted", []


def can_read(role: str, classification: str, allowed: list[str]) -> bool:
    """Same rule as backend/Cavt.Api/Security/AccessPolicy.cs."""
    return role == "admin" or classification == "public" or role in allowed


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
        classification, allowed = permissions(r)
        rec = {
            "id": doc_uuid(i), "source": "diwan" if r["source_system"] == "DIWAN" else "folder",
            "external_ref": r["ref_no"] or r["file_path"], "title": r["title"], "lang": r["language"],
            "department": r["department_en"] or None, "folder_path": "/" + r["folder"],
            "doc_type": "minutes" if r["direction"] == "محضر" else
                        "circular" if r["direction"] == "تعميم" else DOC_TYPE.get(r["doc_type"], "document"),
            "status": STATUS[r["status"]], "classification": classification, "allowed_roles": allowed,
            "file": (rel_base / r["file_path"]).as_posix(),
        }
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
        w = csv.writer(f); w.writerow(["doc_id", "uuid", "title", "classification", "allowed_roles"])
        for i in order:
            w.writerow([i, info[i]["id"], info[i]["title"], info[i]["classification"], " ".join(info[i]["allowed_roles"])])
    print(f"{len(records)} documents -> {out / 'documents.jsonl'}")
    return info


def convert_questions(dataset: Path, info: dict[str, dict], out_file: Path):
    """Our search_queries.csv -> eval questions in the API's format, with expectations recomputed for the API's roles."""
    rows = list(csv.DictReader(open(dataset / "_answer_key" / "search_queries.csv", encoding="utf-8-sig")))
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with open(out_file, "w", encoding="utf-8") as f:
        for q in rows:
            user = USER_MAP[q["user"]]
            targets = [d for d in (q["expected_docs"] + ";" + q["must_not_show"]).split(";") if d in info]
            ok = [d for d in targets if can_read(user, info[d]["classification"], info[d]["allowed_roles"])]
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
