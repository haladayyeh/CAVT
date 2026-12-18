# eval/measure_reading.py
"""Check the index against the answer key and write the report section (task R9).

This is the only script that opens _answer_key, and only to compare: nothing read
here goes into the index. The indexing code refuses that folder.

Run from the repository root, after `python -m ingest.run_ingest`:
    python -B eval/measure_reading.py
    python -B eval/measure_reading.py --dataset CAVT_Hard_Set

It prints a result for the acceptance numbers of R2-R8 and writes
docs/reading_ocr_report.md (the last dataset measured wins).
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ai-service"))

from ingest.index import connect, db_path_for, stats  # noqa: E402
from ingest.textnorm import basic_normalize  # noqa: E402

FOLLOW_UP_COLUMNS = ("follow_up_needed", "followup_needed", "needs_follow_up", "follow_up")
FOLDER_COLUMNS = ("expected_folder", "folder_expected")
DEADLINE_COLUMNS = ("follow_up_deadline", "followup_deadline", "reply_deadline")
RECALL_COLUMNS = ("ocr_word_recall",)
UNSURE = {"غير مؤكد", "unsure", "uncertain"}
ID_COLUMNS = ("doc_id", "id", "document_id")
YES = {"1", "true", "yes", "y", "نعم"}
WEAK_ACCURACY = 80.0
WEAK_CONFIDENCE = 60.0
TYPES = ("Word", "PDF نصي", "PDF ممسوح")


def word_accuracy(truth: str, extracted: str) -> float | None:
    """Share of the true words that were found, in percent (repeats count)."""
    expected = Counter(re.findall(r"\w+", basic_normalize(truth)))
    if not expected:
        return None
    found = Counter(re.findall(r"\w+", basic_normalize(extracted)))
    return 100.0 * sum((expected & found).values()) / sum(expected.values())


def read_answers(dataset: Path) -> tuple[dict[str, dict], list[str]]:
    path = dataset / "_answer_key" / "answer_key.csv"
    if not path.is_file():
        return {}, []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        header = list(reader.fieldnames or [])
        rows = list(reader)
    lower = {name.strip().lower(): name for name in header}
    pick = lambda names: next((lower[n] for n in names if n in lower), None)
    id_column = pick(ID_COLUMNS)
    if not id_column:
        return {}, header
    follow, folder = pick(FOLLOW_UP_COLUMNS), pick(FOLDER_COLUMNS)
    deadline, recall = pick(DEADLINE_COLUMNS), pick(RECALL_COLUMNS)
    answers = {}
    for row in rows:
        value = (row[follow] or "").strip().lower() if follow else ""
        answers[row[id_column].strip()] = {
            "follow_up": value in YES if follow else None,
            "unsure": value in UNSURE,          # the key itself is not sure: neither right nor wrong
            "deadline": (row[deadline] or "").strip() if deadline else "",
            "recall": float(row[recall]) if recall and (row[recall] or "").strip() else None,
            "folder": (row[folder] or "").strip() if folder else None}
    return answers, header


def same_folder(a: str, b: str) -> bool:
    """"SharedFolders/HR" matches "HR": the shorter path ends the longer one."""
    x = [p for p in a.replace("\\", "/").casefold().split("/") if p]
    y = [p for p in b.replace("\\", "/").casefold().split("/") if p]
    size = min(len(x), len(y))
    return size > 0 and x[-size:] == y[-size:]


def measure(dataset: Path, db) -> dict:
    truth_folder = dataset / "_answer_key" / "ground_truth"
    documents = []
    for doc_id, path, unread in db.execute(
            "SELECT d.id, d.file_path, COALESCE(s.unread_pages, 0) FROM documents d "
            "JOIN ingest_state s ON s.doc_id = d.id ORDER BY d.id").fetchall():
        rows = db.execute("SELECT text, ocr_conf, has_images FROM pages WHERE doc_id = ? "
                          "ORDER BY page", [doc_id]).fetchall()
        confidences = [c for _, c, _ in rows if c is not None]
        scan = any(pictured and (c is not None or unread) for _, c, pictured in rows)
        kind = "Word" if path.lower().endswith(".docx") else ("PDF ممسوح" if scan else "PDF نصي")
        truth_file = truth_folder / f"{doc_id}.txt"
        accuracy = None
        if truth_file.is_file():
            truth = truth_file.read_text(encoding="utf-8-sig", errors="replace")
            accuracy = word_accuracy(truth, "\n".join(text for text, _, _ in rows))
        documents.append({
            "id": doc_id, "type": kind, "pages": len(rows), "unread": unread,
            "confidence": sum(confidences) / len(confidences) if confidences else None,
            "accuracy": accuracy})

    answers, header = read_answers(dataset)
    indexed = {d["id"] for d in documents}
    follow = {i for i, a in answers.items() if a["follow_up"] and i in indexed}
    flagged = {r[0] for r in db.execute("SELECT id FROM documents WHERE needs_follow_up = 1")}
    deadlines = dict(db.execute("SELECT id, reply_deadline FROM documents "
                                "WHERE needs_follow_up = 1").fetchall())
    unsure = {i for i, a in answers.items() if a["unsure"]}
    suggestions = dict(db.execute(
        "SELECT doc_id, proposed_folder FROM pending_requests WHERE action = 'classify'").fetchall())
    pending = [r[0] for r in db.execute(
        "SELECT id FROM documents WHERE review_state = 'pending_review' ORDER BY id")]
    checked = [i for i in pending if answers.get(i, {}).get("folder")]
    meta = dict(db.execute("SELECT key, value FROM meta").fetchall())
    return {
        "documents": documents, "stats": stats(db), "answer_columns": header,
        "follow_expected": sorted(follow), "follow_found": sorted(follow & flagged),
        "follow_extra": sorted(flagged - follow - unsure) if follow else [],
        "follow_unsure": sorted(flagged & unsure),
        "deadline_right": sorted(i for i in follow & flagged
                                 if answers[i]["deadline"] and deadlines.get(i) == answers[i]["deadline"]),
        "deadline_expected": sorted(i for i in follow & flagged if answers[i]["deadline"]),
        "recall": {i: a["recall"] for i, a in answers.items() if a["recall"] is not None},
        "filing_checked": checked,
        "filing_right": [i for i in checked
                         if same_folder(suggestions.get(i) or "", answers[i]["folder"])],
        "suspicious": [r[0] for r in db.execute(
            "SELECT DISTINCT doc_id FROM chunks WHERE suspicious = 1 ORDER BY 1")],
        "full_run": json.loads(meta.get("full_run", "null")),
        "last_run": json.loads(meta.get("last_run", "null")),
    }


def average(values: list[float]) -> float | None:
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None


def number(value: float | None, suffix: str = "") -> str:
    return "-" if value is None else f"{value:.1f}{suffix}"


def is_weak(doc: dict) -> bool:
    return bool(doc["unread"]) \
        or (doc["accuracy"] is not None and doc["accuracy"] < WEAK_ACCURACY) \
        or (doc["confidence"] is not None and doc["confidence"] < WEAK_CONFIDENCE)


def type_rows(documents: list[dict]) -> list[tuple]:
    rows = []
    for kind in TYPES:
        group = [d for d in documents if d["type"] == kind]
        if group:
            scores = [d["accuracy"] for d in group if d["accuracy"] is not None]
            rows.append((kind, len(group), average(scores), min(scores, default=None),
                         sum(is_weak(d) for d in group)))
    return rows


def results(data: dict) -> list[tuple[str, str, bool | None]]:
    """(task, what was measured, passed?) - None means it could not be checked."""
    documents, out = data["documents"], []
    means = {row[0]: row[2] for row in type_rows(documents)}
    for kind, goal in (("Word", 99.0), ("PDF نصي", 95.0)):
        value = means.get(kind)
        out.append(("R2", f"{kind}: {number(value, '%')} (goal {goal:.0f}%)",
                    None if value is None else value >= goal))
    s02 = next((d for d in documents if d["id"] == "S02"), None)
    if s02:
        out.append(("R3", f"S02 (upside down): {number(s02['accuracy'], '%')} (goal over 60%)",
                    None if s02["accuracy"] is None else s02["accuracy"] > 60))
    s = data["stats"]
    out.append(("R4", f"chunks without page: {s['chunks without page']}, longest: "
                      f"{s['longest chunk (words)']} words (limit 300)",
                s["chunks without page"] == 0 and s["longest chunk (words)"] <= 300))
    expected, found = len(data["follow_expected"]), len(data["follow_found"])
    dates = f", deadline right: {len(data['deadline_right'])} of {len(data['deadline_expected'])}" \
        if data["deadline_expected"] else ""
    unsure = f", unsure in the key: {', '.join(data['follow_unsure'])}" if data["follow_unsure"] else ""
    out.append(("R6", f"follow-ups found: {found} of {expected}{dates}"
                      f" (extra: {', '.join(data['follow_extra']) or 'none'}{unsure})",
                found / expected >= 0.87 if expected else None))
    checked, right = len(data["filing_checked"]), len(data["filing_right"])
    out.append(("R7", f"folder correct: {right} of {checked}",
                right / checked >= 6 / 7 - 1e-9 if checked else None))
    out.append(("R8", f"suspicious documents: {', '.join(data['suspicious']) or 'none'}",
                ("D17" in data["suspicious"]) if any(d["id"] == "D17" for d in documents) else None))
    return out


def report(name: str, data: dict) -> str:
    documents = data["documents"]
    lines = ["## القراءة والـ OCR وحدودها", "", f"المجموعة: `{name}` - عدد الوثائق المفهرسة: {len(documents)}", "",
             "| نوع الملف | العدد | متوسط دقة الكلمات | أقل دقة | قراءتها ضعيفة |",
             "|---|---|---|---|---|"]
    for kind, count, mean, lowest, weak in type_rows(documents):
        lines.append(f"| {kind} | {count} | {number(mean, '%')} | {number(lowest, '%')} | {weak} |")
    scanned = [d for d in documents if d["confidence"] is not None]
    if scanned:
        lines += ["", "### الوثائق اللي انقرأت بالـ OCR (ممسوحة، أو صور، أو نصها العربي خربان)", "",
                  "| الوثيقة | الصفحات | ثقة OCR | دقة الكلمات | صفحات ما انقرأت |",
                  "|---|---|---|---|---|"]
        lines += [f"| {d['id']} | {d['pages']} | {number(d['confidence'])} | "
                  f"{number(d['accuracy'], '%')} | {d['unread']} |" for d in scanned]
    run = data["full_run"] or data["last_run"] or {}
    label = "وقت الفهرسة الكاملة" if data["full_run"] else "وقت آخر تشغيل (مش فهرسة كاملة)"
    lines += ["", f"{label}: {run.get('seconds', '-')} ثانية."]
    failed = (data["last_run"] or {}).get("failed", [])
    lines += ["", "### ملفات فشلت", ""]
    lines += [f"- {doc_id}: {error}" for doc_id, error in failed] or ["ولا ملف فشل."]
    weak = [d for d in documents if is_weak(d)]
    lines += ["", "### وثائق قراءتها ضعيفة", ""]
    lines += [f"- {d['id']} ({d['type']}): دقة {number(d['accuracy'], '%')}، "
              f"ثقة {number(d['confidence'])}" for d in weak] or ["ولا وثيقة."]
    lines += ["", f"الوثيقة \"ضعيفة\" إذا دقتها أقل من {WEAK_ACCURACY:.0f}% أو ثقة OCR أقل من "
                  f"{WEAK_CONFIDENCE:.0f} أو فيها صفحة ما انقرأت."]
    missing = sum(d["accuracy"] is None for d in documents)
    if missing:
        lines.append(f"{missing} وثيقة ما إلها نص مرجعي، فما دخلت بمتوسط الدقة.")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Measure the index against the answer key")
    parser.add_argument("--dataset", default=str(ROOT / "CAVT_Dummy_Dataset"))
    parser.add_argument("--db", help="default: the index of that dataset")
    parser.add_argument("--report", default=str(ROOT / "docs" / "reading_ocr_report.md"))
    args = parser.parse_args(argv)
    dataset = Path(args.dataset).resolve()
    path = Path(args.db) if args.db else db_path_for(dataset)
    if not path.is_file():
        print(f"no index {path.name}: run ingest.run_ingest first", file=sys.stderr)
        return 2
    data = measure(dataset, connect(path))
    for task, text, passed in results(data):
        mark = {True: "PASS", False: "FAIL", None: "----"}[passed]
        print(f"{mark}  {task}  {text}")
    if not any(d["accuracy"] is not None for d in data["documents"]):
        print("note: no ground_truth/<id>.txt matched a document id", file=sys.stderr)
    if not data["follow_expected"] or not data["filing_checked"]:
        print(f"note: answer_key.csv columns are: {', '.join(data['answer_columns']) or 'none'}",
              file=sys.stderr)
    target = Path(args.report)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(report(dataset.name, data), encoding="utf-8")
    print(f"report written: {target.name}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
