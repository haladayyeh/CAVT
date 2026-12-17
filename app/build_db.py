# -*- coding: utf-8 -*-
"""المرحلة 1: بناء قاعدة البيانات من الصفر وتعبئتها بالمستخدمين ومعلومات الوثائق.

التشغيل:  python build_db.py
الناتج:   data/cavt.db  (ملف واحد، ممكن إعادة بنائه بأي وقت)
"""
import argparse, csv, sqlite3, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ap = argparse.ArgumentParser()
ap.add_argument("--data", default=str(ROOT / "CAVT_Dummy_Dataset"), help="مجلد الداتا الوهمية")
ap.add_argument("--db", default=str(ROOT / "app" / "data" / "cavt.db"), help="مكان ملف القاعدة")
args = ap.parse_args()
DATA, DB = Path(args.data), Path(args.db)

def none(v):               # الخانة الفاضية بالـ CSV صارت NULL بالقاعدة
    v = (v or "").strip()
    return v if v else None
def integer(v):
    v = none(v)
    return int(v) if v is not None else None

DB.parent.mkdir(parents=True, exist_ok=True)
if DB.exists():
    DB.unlink()            # نبني من الصفر كل مرة، عشان ما يضل شي قديم

con = sqlite3.connect(DB)
con.execute("PRAGMA foreign_keys = ON")
con.executescript((HERE / "schema.sql").read_text(encoding="utf-8"))

with open(DATA / "users.csv", encoding="utf-8-sig", newline="") as f:
    users = [(r["id"], r["name"], r["role"], none(r["department"])) for r in csv.DictReader(f)]
con.executemany("INSERT INTO users VALUES (?,?,?,?)", users)

with open(DATA / "manifest.csv", encoding="utf-8-sig", newline="") as f:
    man = list(csv.DictReader(f))
ref_to_id = {r["ref_no"]: r["id"] for r in man if r["ref_no"]}     # رقم الكتاب ← رقم الوثيقة

rows = []
for r in man:
    pending = "_PendingReview" in r["file_path"]
    rows.append((
        r["id"], r["title"], r["source_system"], none(r["department"]), integer(r["classification_level"]),
        none(r["status"]), integer(r["version"]), none(r["supersedes"]), none(r["doc_date"]), none(r["owner"]),
        r["language"], r["format"], none(r["doc_type"]), r["file_path"], none(r["tags"]),
        none(r["direction"]), none(r["counterparty"]), none(r["ref_no"]), none(r["in_reply_to"]),
        ref_to_id.get(r["in_reply_to"]) if r["in_reply_to"] else None,
        none(r["uploaded_by"]), "pending_review" if pending else "approved"))
with con:                                             # عملية وحدة: يا كلها تنجح يا ولا شي
    con.executemany("INSERT INTO documents (id,title,source_system,department,level,status,version,supersedes,"
                    "doc_date,owner,language,format,doc_type,file_path,tags,direction,counterparty,ref_no,"
                    "in_reply_to,in_reply_to_doc,uploaded_by,review_state) VALUES (" + ",".join("?" * 22) + ")", rows)

# ---------- فحوصات ----------
bad_fk = con.execute("PRAGMA foreign_key_check").fetchall()
integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
missing = [r["file_path"] for r in man if not (DATA / r["file_path"]).exists()]
n_docs = con.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
n_users = con.execute("SELECT COUNT(*) FROM users").fetchone()[0]
print(f"المستخدمون: {n_users} | الوثائق: {n_docs} | القطع: {con.execute('SELECT COUNT(*) FROM chunks').fetchone()[0]} (بتتعبى بالمرحلة 2)")
print(f"فحص سلامة القاعدة: {integrity} | علاقات مكسورة: {len(bad_fk)} | ملفات ناقصة: {len(missing)}")
con.close()
sys.exit(1 if (bad_fk or missing or integrity != 'ok' or n_docs != len(man)) else 0)
