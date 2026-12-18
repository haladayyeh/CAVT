# ai-service/ingest/followups.py
"""Which diwan letters still need a reply (task R6).

A letter (incoming or outgoing) needs follow-up when no other letter replies to it
and:  incoming - it contains a word of request, or a date to answer by;  outgoing - it
asks for a reply. "Replies to it" is read from the manifest: in_reply_to holds the
reference number of the letter answered (IN/2026/0020), which is matched with ref_no.
The deadline is the first date after قبل / بحلول / أقصاه / حتى / by / before, written
as 2027-01-15, 15/01/2027 (day first), 15 كانون الثاني 2027 or January 15, 2027.
A deadline can also be a period: "خلال 30 يوماً من تاريخه" / "within 30 days" is the
date of the letter plus those days. The title written in the manifest counts as a
place to look for a word of request, because a badly scanned letter may keep only its
title. The word lists are the ones written in the work split. run_ingest.py runs this;
alone:  python -m ingest.followups --dataset ../CAVT_Dummy_Dataset
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import date, timedelta

from .index import DEFAULT_DATASET, connect, db_path_for
from .manifest import letter_direction
from .textnorm import basic_normalize

ASKED_IN = ("نرجو", "يرجى", "الرجاء", "نطلب", "تطلب", "يطلب", "نعترض", "اعتراض", "الرد",
            "موعد أقصاه", "ساري حتى", "please", "request", "reply", "appreciate", "confirm")
ASKED_OUT = ("نرجو الرد", "نرجو التكرم", "الرد بحلول", "الرد قبل",
             "please confirm", "please send", "reply by")
BEFORE_DATE = ("حتى", "أقصاه", "بحلول", "قبل", "by", "before")
# words that may stand between "before" and the date
BETWEEN = ("تاريخ", "تاريخه", "يوم", "موعد", "الموافق", "الأحد", "الاثنين", "الثلاثاء",
           "الأربعاء", "الخميس", "الجمعة", "السبت", "the")
MONTH_NAMES = (
    ("كانون الثاني", "يناير", "january", "jan"), ("شباط", "فبراير", "february", "feb"),
    ("آذار", "مارس", "march", "mar"), ("نيسان", "أبريل", "april", "apr"),
    ("أيار", "مايو", "may"), ("حزيران", "يونيو", "june", "jun"),
    ("تموز", "يوليو", "july", "jul"), ("آب", "أغسطس", "august", "aug"),
    ("أيلول", "سبتمبر", "september", "sept", "sep"), ("تشرين الأول", "أكتوبر", "october", "oct"),
    ("تشرين الثاني", "نوفمبر", "november", "nov"), ("كانون الأول", "ديسمبر", "december", "dec"),
)
MONTHS = {basic_normalize(name): number
          for number, names in enumerate(MONTH_NAMES, start=1) for name in names}


def _any_of(words) -> str:
    # the words are normalised like the text, so "الرجاء" still matches;
    # longer words come first, so "تاريخه" is not read as "تاريخ"
    normalized = sorted({basic_normalize(word) for word in words}, key=len, reverse=True)
    return "|".join(re.escape(word) for word in normalized)


REQ_IN = re.compile(f"({_any_of(ASKED_IN)})", re.IGNORECASE)
TITLE_REQ = re.compile(f"({_any_of(ASKED_IN + ('طلب', 'request'))})", re.IGNORECASE)
REQ_OUT = re.compile(f"({_any_of(ASKED_OUT)})", re.IGNORECASE)
_MONTH = rf"(?:{_any_of(MONTHS)})"
DEADLINE = re.compile(
    rf"(?:{_any_of(BEFORE_DATE)})[\s:،,.\-–]*(?:(?:{_any_of(BETWEEN)})[\s:،,.\-–]+)*"
    rf"(?:(?P<y1>\d{{4}})[-/.](?P<m1>\d{{1,2}})[-/.](?P<d1>\d{{1,2}})"      # 2027-01-15
    rf"|(?P<d2>\d{{1,2}})[-/.](?P<m2>\d{{1,2}})[-/.](?P<y2>\d{{4}})"       # 15/01/2027
    rf"|(?P<d3>\d{{1,2}})\s+(?:من\s+)?(?P<m3>{_MONTH})\s*[,،]?\s*(?P<y3>\d{{4}})"
    rf"|(?P<m4>{_MONTH})\s+(?P<d4>\d{{1,2}})(?:st|nd|rd|th)?\s*[,،]?\s*(?P<y4>\d{{4}}))",
    re.IGNORECASE)


# "within 30 days of its date": a scan often reads "يوما" as noise, so an unknown unit
# word is trusted only when "من تاريخه" (from its date) or "من استلام" follows it
PERIOD = re.compile(rf"(?:{_any_of(('خلال', 'ضمن', 'within'))})\s+(?P<n>\d{{1,3}})\s+(?P<unit>[^\s\d.،,;:]+)",
                    re.IGNORECASE)
_FROM_DATE = re.compile(rf"\s*(?:{_any_of(('من تاريخ', 'من استلام', 'of the date', 'of receipt'))})")
_DAYS = {basic_normalize(word) for word in ("يوم", "يوما", "ايام", "أيام", "days", "day")}
_WEEKS = {basic_normalize(word) for word in ("اسبوع", "أسبوع", "اسابيع", "أسابيع", "weeks", "week")}


def find_period(normalized: str, letter_date: str | None) -> str | None:
    """The deadline of a period such as "within 30 days": letter date + the days."""
    if not letter_date:
        return None
    try:
        start = date.fromisoformat(letter_date[:10])
    except ValueError:
        return None
    for found in PERIOD.finditer(normalized):
        days, unit = int(found.group("n")), found.group("unit").lower()
        known = unit in _DAYS or unit in _WEEKS
        if not (known or _FROM_DATE.match(normalized, found.end())) or not 1 <= days <= 365:
            continue
        return (start + timedelta(days=days * (7 if unit in _WEEKS else 1))).isoformat()
    return None


def find_deadline(normalized: str) -> str | None:
    """The first real date after a "before" word, as YYYY-MM-DD."""
    for found in DEADLINE.finditer(normalized):
        parts = {name[0]: value for name, value in found.groupdict().items() if value}
        month = parts["m"]
        month = int(month) if month.isdigit() else MONTHS[month.lower()]
        try:
            return date(int(parts["y"]), month, int(parts["d"])).isoformat()
        except ValueError:      # for example 31/02: not a date, look further
            continue
    return None


def check_letter(text: str, direction: str, title: str = "",
                 letter_date: str | None = None) -> tuple[bool, str | None]:
    """(asks for something, deadline) for one letter."""
    normalized = basic_normalize(text)
    deadline = find_deadline(normalized) or find_period(normalized, letter_date)
    if direction == "incoming":
        # a date to answer by is a request, even when the word of request was read wrongly
        asks = (bool(REQ_IN.search(normalized)) or deadline is not None
                or bool(TITLE_REQ.search(basic_normalize(title))))
    else:
        asks = bool(REQ_OUT.search(normalized))
    return (True, deadline) if asks else (False, None)


def _parts(value: str | None) -> list[str]:
    return [part.strip() for part in re.split(r"[;,|]", value or "") if part.strip()]


def update_followups(db) -> list[tuple[str, str | None]]:
    """Mark the letters that need a reply; returns (id, deadline) for each."""
    documents = db.execute("SELECT id, direction, ref_no, in_reply_to, in_reply_to_doc, "
                           "title, doc_date FROM documents").fetchall()
    id_of_ref = {row[2]: row[0] for row in documents if row[2]}
    answered = set()                            # letters that another letter replies to
    for _, _, _, reply_ref, reply_doc, *_ in documents:
        answered.update(_parts(reply_doc))
        answered.update(id_of_ref[ref] for ref in _parts(reply_ref) if ref in id_of_ref)
    db.execute("UPDATE documents SET needs_follow_up = 0, reply_deadline = NULL")
    found = []
    for doc_id, direction, _, _, _, title, doc_date in sorted(documents):
        way = letter_direction(direction)
        if not way or doc_id in answered:
            continue
        text = "\n".join(row[0] for row in db.execute(
            "SELECT text FROM pages WHERE doc_id = ? ORDER BY page", [doc_id]))
        needed, deadline = check_letter(text, way, title or "", doc_date)
        if needed:
            db.execute("UPDATE documents SET needs_follow_up = 1, reply_deadline = ? WHERE id = ?",
                       [deadline, doc_id])
            found.append((doc_id, deadline))
    db.commit()
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Find letters that need a reply")
    parser.add_argument("--dataset", default=str(DEFAULT_DATASET))
    parser.add_argument("--db")
    args = parser.parse_args(argv)
    path = args.db or db_path_for(args.dataset)
    found = update_followups(connect(path))
    for doc_id, deadline in found:
        print(f"{doc_id}  deadline: {deadline or '-'}")
    print(f"{len(found)} letter(s) need follow-up", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
