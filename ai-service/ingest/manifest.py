# ai-service/ingest/manifest.py
"""Read manifest.csv: which files to index and what is known about each one.

Column names are matched from a list of likely names; what the manifest does not
say is taken from the folder of the file (department, incoming/outgoing,
_PendingReview). `python -m ingest.run_ingest --check` shows what was matched.
"""
from __future__ import annotations

import csv
import re
from pathlib import Path, PurePosixPath

from .extract import check_allowed
from .pipeline import manifest_documents
from .textnorm import basic_normalize

COLUMNS = {
    "id": ("doc_id", "id", "document_id"),
    "title": ("title", "doc_title", "title_ar", "title_en", "subject", "name"),
    "source_system": ("source_system", "source"),
    "department": ("department", "dept", "owner_department"),
    "folder": ("folder", "folder_path"),
    "level": ("classification_level", "classification", "level", "confidentiality",
              "security_level"),
    "owner": ("owner", "responsible", "responsible_person"),
    "status": ("status", "doc_status"),
    "version": ("version", "version_label", "version_no"),
    "supersedes": ("supersedes", "supersedes_id"),
    "date": ("doc_date", "date", "issue_date", "effective_date"),
    "language": ("language", "lang"),
    "format": ("format", "file_format"),
    "doc_type": ("doc_type", "type"),
    "tags": ("tags",),
    "review_state": ("review_state",),
    "direction": ("direction",),
    "counterparty": ("counterparty", "correspondent"),
    "ref_no": ("ref_no", "reference", "reference_no"),
    "in_reply_to": ("in_reply_to", "in_reply_to_doc", "reply_to_doc", "reply_to"),
    "uploaded_by": ("uploaded_by", "uploader"),
}
DIRECTIONS = {"incoming": "incoming", "in": "incoming", "وارد": "incoming",
              "outgoing": "outgoing", "out": "outgoing", "صادر": "outgoing"}
STATUSES = ("معتمد", "مسودة", "مُلغى", "غير مؤكد")
FORMATS = ("docx", "pdf-text", "pdf-scan")


def _match(header: list[str]) -> dict[str, str]:
    lower = {name.strip().lower(): name for name in header}
    found = {}
    for field, names in COLUMNS.items():
        for name in names:
            if name in lower:
                found[field] = lower[name]
                break
    return found


def load_manifest(manifest: str | Path) -> tuple[list[dict], dict[str, str], list[str]]:
    """(documents, {field: column used}, all column names)."""
    manifest = check_allowed(manifest)
    located = manifest_documents(manifest)          # skips rows that point at answer_key
    with manifest.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = dict(enumerate(reader, start=2))
        header = list(reader.fieldnames or [])
    columns = _match(header)

    documents, seen = [], set()
    for entry in located:
        row = rows[entry["line"]]
        doc = {field: (row.get(column) or "").strip() for field, column in columns.items()}
        name = entry["name"].replace("\\", "/") if entry["name"] else ""
        relative = PurePosixPath(name)
        parts = [part.lower() for part in relative.parts]
        doc.update(line=entry["line"], path=entry["path"], name=name)
        doc["id"] = doc.get("id") or relative.stem or f"line{entry['line']}"
        if doc["id"] in seen:
            raise ValueError(f"manifest line {entry['line']}: id {doc['id']} appears twice")
        seen.add(doc["id"])
        doc["title"] = doc.get("title") or relative.stem
        doc["folder"] = doc.get("folder") or (relative.parent.as_posix() if name else "")
        if not doc.get("department") and "sharedfolders" in parts[:-2]:
            folder_name = relative.parts[parts.index("sharedfolders") + 1]
            if not folder_name.startswith("_"):          # _PendingReview is not a department
                doc["department"] = folder_name
        if not doc.get("direction"):
            # a letter without the column: the folder says which way it went
            doc["direction"] = next((word for part, word in
                                     (("incoming", "وارد"), ("outgoing", "صادر")) if part in parts), "")
        pending = "_pendingreview" in parts
        doc["review_state"] = doc.get("review_state") or ("pending_review" if pending else "approved")
        documents.append(doc)
    return documents, columns, header


def letter_direction(value: str | None) -> str:
    """'incoming', 'outgoing' or '' for the word the manifest uses (وارد, صادر, in, out...)."""
    return DIRECTIONS.get((value or "").strip().lower(), "")


def _number(value: str | None) -> int | None:
    found = re.search(r"\d+", value or "")
    return int(found.group()) if found else None


def document_rows(documents: list[dict], user_ids: set[str]) -> list[tuple]:
    """Rows for the documents table, in the shape of app/schema.sql.

    The same mapping as app/build_db.py, made tolerant: a value the table would refuse
    (an unknown status, a level over 3) becomes empty instead of stopping the run.
    """
    ref_to_id = {doc["ref_no"]: doc["id"] for doc in documents if doc.get("ref_no")}
    known = {doc["id"] for doc in documents}
    statuses = {basic_normalize(status): status for status in STATUSES}
    rows = []
    for doc in documents:
        name = doc["name"] or ""
        parts = [part.lower() for part in PurePosixPath(name).parts]
        reply = doc.get("in_reply_to") or ""
        reply_doc = ref_to_id.get(reply) or (reply if reply in known else "")
        level = _number(doc.get("level"))
        suffix = PurePosixPath(name).suffix.lower()
        kind = doc.get("format") if doc.get("format") in FORMATS else (
            "docx" if suffix == ".docx" else "pdf-text")
        source = doc.get("source_system")
        if source not in ("DIWAN", "SharedFolders"):
            source = "DIWAN" if parts[:1] == ["diwan"] else "SharedFolders"
        supersedes = doc.get("supersedes") if doc.get("supersedes") in known else None
        rows.append((
            doc["id"], doc.get("title") or doc["id"], source, doc.get("department") or None,
            level if level is not None and 0 <= level <= 3 else None,
            statuses.get(basic_normalize(doc.get("status") or "")),
            _number(doc.get("version")), supersedes, doc.get("date") or None,
            doc.get("owner") or None, doc.get("language") if doc.get("language") in ("ar", "en") else "ar",
            kind, doc.get("doc_type") or None, name or doc["id"], doc.get("tags") or None,
            doc.get("direction") or None, doc.get("counterparty") or None,
            doc.get("ref_no") or None, reply or None, reply_doc or None,
            doc.get("uploaded_by") if doc.get("uploaded_by") in user_ids else None,
            doc["review_state"]))
    return rows
