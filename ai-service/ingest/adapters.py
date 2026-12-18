# ai-service/ingest/adapters.py
"""What the PostgreSQL tables of db/init.sql need besides documents and chunks.

docs/ai-team.md gives the reader two more jobs, and both end up in the database:
  * follow-ups: documents.reply_status ('pending' / 'not_required') and
    documents.due_date, found in the text of a letter (followups.py does the reading);
  * filing suggestions for new uploads: one row in pending_actions, type
    'file_document', payload as in docs/api-contract.md, from the rules of the
    classification guide (filing_rules.json). Nothing is ever moved.

Only functions on plain dicts: no database, no model. ingest.py calls them.
"""
from __future__ import annotations

import json
from pathlib import Path

from .followups import check_letter
from .textnorm import basic_normalize

RULES_FILE = Path(__file__).with_name("filing_rules.json")
LOW_OCR = 60            # page confidence (0-100) under which "nothing was asked" is not trusted
PENDING_FOLDER = "_pendingreview"   # where the new uploads wait (SharedFolders/_PendingReview/...)
PROPOSER = "ingest"     # pending_actions.proposed_by


def load_rules(path: str | Path = RULES_FILE) -> list[dict]:
    path = Path(path)
    if not path.is_file():
        return []
    return json.loads(path.read_text(encoding="utf-8")).get("rules", [])


def page_text(pages: list[dict]) -> str:
    return "\n".join(page["text"] for page in pages if page.get("text"))


def followup_fields(rec: dict, pages: list[dict]) -> dict:
    """reply_status and due_date to add to the record of a letter; {} for other documents.

    The record may already say 'replied' (data/convert_cavt.py matches the reference
    numbers): that stays. A bad scan can show that something was asked (a date, or the
    word of request in the title) but not that nothing was: then the status stays
    empty, which the agent reports as unknown.
    """
    direction = rec.get("direction")
    if direction not in ("incoming", "outgoing"):
        return {}
    asks, deadline = check_letter(page_text(pages), direction, rec.get("title") or "",
                                  rec.get("doc_date"))
    confs = [page["ocr_conf"] for page in pages if page.get("ocr_conf") is not None]
    poor = bool(confs) and min(confs) < LOW_OCR
    if rec.get("reply_status") == "replied":
        status = "replied"
    elif asks:
        status = "pending"
    else:
        status = None if poor else "not_required"
    fields = {}
    if status:
        fields["reply_status"] = status
    if deadline and not rec.get("due_date"):
        fields["due_date"] = deadline
    return fields


def is_new_upload(rec: dict) -> bool:
    return PENDING_FOLDER in (rec.get("folder_path") or "").lower()


def filing_payload(rec: dict, text: str, rules: list[dict] | None = None) -> dict | None:
    """The payload of a 'file_document' action for a new upload, or None.

    The rule with most keywords found in the title and the text wins. confidence is a
    simple score of that count (1 keyword 0.75, 2 keywords 0.9, 3 or more 0.95), not a
    probability. The reason names the rule only, never another document: the person who
    uploaded the file may not be allowed to see it.
    """
    if not is_new_upload(rec):
        return None
    rules = load_rules() if rules is None else rules
    haystack = basic_normalize(f"{rec.get('title') or ''}\n{text}")
    best, best_count = None, 0
    for rule in rules:
        count = sum(basic_normalize(keyword) in haystack for keyword in rule.get("keywords", []))
        if count >= max(1, rule.get("min_matches", 1)) and count > best_count:
            best, best_count = rule, count
    if best is None:
        return None
    return {
        "suggestedFolder": "/" + best["folder"].strip("/"),
        "owner": best.get("owner"),
        "tags": best.get("tags", []),
        "reason": "قاعدة من دليل التصنيف: " + best["name"].split(": ", 1)[-1],
        "confidence": round(min(0.95, 0.6 + 0.15 * best_count), 2),
        # not in the contract of docs/api-contract.md: extra keys of the same JSON
        "suggestedDepartment": best.get("department"),
        "suggestedLevel": best.get("level"),
    }
