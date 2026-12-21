# ai-service/ingest/chunk.py
"""Split pages into chunks for the index (task R4).

    chunk_pages(pages, source_path, meta={"title": ..., "department": ...})
    -> [{"text", "source", "page", "chunk_index", "section",
         "ocr_conf", "needs_ocr", "has_images"}]

Rules:
  * sentences end at . ! ? ؟ or a new line; numbers such as 3,000 or 2.5 stay whole;
  * a chunk is 150-250 words and never more than 300, and never crosses a page;
  * the last sentence of a chunk is repeated at the start of the next one;
  * a heading (الفصل، المادة، Section ...) starts a new chunk;
  * a table row ("Col: Val | Col: Val") is never cut (unless longer than 300 words);
  * with `meta`, every chunk starts with [title | department | status | version | date];
  * a chunk inside a section that does not start with its heading carries it on its second line
    ("§ الفصل الخامس: الإجازات"), so a passage deep in a long manual still says what it is about
    (search by words and by meaning, and the LLM). It counts towards the 300 words.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

from .extract import check_allowed

MIN_WORDS = 150
MAX_WORDS = 250
HARD_LIMIT = 300             # header included
OVERLAP_LIMIT = 60           # a longer last sentence is not repeated
HEADER_FIELDS = ("title", "department", "status", "version", "date")
CELL_SEPARATOR = " | "
SECTION_MARK = "§ "
SECTION_WORDS = 13           # room kept for the section line: heading_title() keeps at most 12 words
SENTENCE_END = re.compile(r"(?<=[.!?؟…])\s+")
LIST_MARKER = re.compile(r"^\(?(?:\d{1,3}|[أ-ي]|[a-zA-Z])[.)]$")   # "1." or "أ." alone
SPACES = re.compile(r"[ \t\u00a0]+")
MARKER = r"(?:(?:الفصل|المادة|الباب)(?![\w])|(?:section|chapter|article)\b)"
NUMBERED_HEADING = re.compile(
    rf"^{MARKER}\s*[\(\[]?\s*(?:\d+|[IVX]+\b|الأول|الثان|الثالث|الرابع|الخامس|السادس|"
    r"السابع|الثامن|التاسع|العاشر)", re.IGNORECASE)
NAMED_HEADING = re.compile(rf"^{MARKER}", re.IGNORECASE)
SHORT_HEADING_WORDS = 8

# a unit is (separator before it, text, kind: "text" | "row" | "heading")
Unit = tuple[str, str, str]


def words(text: str) -> int:
    return len(text.split())


def is_heading(line: str) -> bool:
    if NUMBERED_HEADING.match(line):
        return True
    return bool(NAMED_HEADING.match(line)) and words(line) <= SHORT_HEADING_WORDS \
        and not line.endswith(".")


def heading_title(line: str) -> str:
    if words(line) > 12:
        line = line.split(":")[0] if ":" in line[:60] else " ".join(line.split()[:8])
    return line.strip(" :-")


def with_section(body: str, title: str | None) -> str:
    """The body, with "§ <section heading>" on top when the body does not already start with that heading."""
    if not title:
        return body
    first = body.lstrip().split("\n", 1)[0].strip()
    if is_heading(first) and heading_title(first) == title:
        return body
    return f"{SECTION_MARK}{title}\n{body}"


def header(meta: dict | None) -> str:
    values = [str((meta or {}).get(field) or "").strip() for field in HEADER_FIELDS]
    if not any(values):
        return ""
    return "[" + " | ".join(value or "-" for value in values) + "]"


def chunk_pages(pages: list[dict], source_path: str | os.PathLike, meta: dict | None = None,
                max_words: int = MAX_WORDS, min_words: int = MIN_WORDS,
                hard_limit: int = HARD_LIMIT) -> list[dict]:
    """Raises ValueError for answer_key sources and for impossible sizes."""
    head = header(meta)
    budget = hard_limit - words(head) - SECTION_WORDS   # words left for the body
    if budget < 1 or max_words < 1 or not 0 <= min_words <= max_words:
        raise ValueError("need 0 <= min_words <= max_words and room for the header")
    target = min(max_words, budget)
    check_allowed(source_path)
    path = Path(source_path)
    # never store a folder of this machine in the index
    source = path.name if path.is_absolute() else path.as_posix()

    chunks: list[dict] = []
    section = None
    for page in pages:
        units = list(_units(page.get("text", ""), target))
        for body, title, section in _pack(units, target, min(min_words, target), budget, section):
            text = with_section(body, title)
            chunks.append({"text": f"{head}\n{text}" if head else text, "source": source,
                           "page": page["page"], "chunk_index": len(chunks),
                           "section": title, "ocr_conf": page.get("ocr_conf"),
                           "needs_ocr": page.get("needs_ocr", False),
                           "has_images": page.get("has_images", False)})
    return chunks


def _cut(text: str, limit: int):
    tokens = text.split()
    for start in range(0, len(tokens), limit):
        yield " ".join(tokens[start:start + limit])


def _cut_row(row: str, limit: int):
    """A table row that is too long is cut between cells."""
    current = ""
    for cell in row.split(CELL_SEPARATOR):
        candidate = f"{current}{CELL_SEPARATOR}{cell}" if current else cell
        if words(candidate) <= limit:
            current = candidate
            continue
        if current:
            yield current
        *full, current = list(_cut(cell, limit)) or [""]
        yield from full
    if current:
        yield current


def _sentences(line: str):
    pending = ""
    for piece in SENTENCE_END.split(line):
        piece = f"{pending} {piece}" if pending else piece
        if LIST_MARKER.match(piece):      # "1." belongs to the sentence after it
            pending = piece
            continue
        pending = ""
        yield piece
    if pending:
        yield pending


def _units(text: str, limit: int):
    # a cut sentence leaves room for the repeated one
    room = limit - OVERLAP_LIMIT if limit > 2 * OVERLAP_LIMIT else limit
    for line in text.split("\n"):
        line = SPACES.sub(" ", line).strip()
        if not line:
            continue
        if CELL_SEPARATOR in line:
            for part in ([line] if words(line) <= limit else _cut_row(line, limit)):
                yield "\n", part, "row"
            continue
        kind = "heading" if is_heading(line) else "text"
        separator = "\n"
        for sentence in _sentences(line):
            parts = [sentence] if words(sentence) <= limit else _cut(sentence, room)
            for part in parts:
                yield separator, part, kind
                separator, kind = " ", "text"


def _join(units: list[Unit]) -> str:
    return "".join((sep if i else "") + text for i, (sep, text, _) in enumerate(units))


def _pack(units: list[Unit], target: int, minimum: int, budget: int, section: str | None):
    """Yield (body, section of the chunk, section in effect at that point)."""
    current: list[Unit] = []
    count, fresh, title = 0, 0, section    # fresh = units that are not a repeat

    for unit in units:
        _, text, kind = unit
        size = words(text)
        new_section = kind == "heading"
        only_headings = all(u[2] == "heading" for u in current)
        if new_section:
            if fresh and not only_headings:
                yield _join(current), title, section
                current, count, fresh = [], 0, 0
            elif not fresh:
                current, count = [], 0          # no repeat across sections
        elif fresh and count + size > target and (count >= minimum or count + size > budget):
            yield _join(current), title, section
            last = current[-1]
            repeat = last[2] == "text" and words(last[1]) <= OVERLAP_LIMIT \
                and words(last[1]) + size <= budget
            current = [last] if repeat else []
            count, fresh = words(last[1]) if repeat else 0, 0
        if fresh == 0 and count + size > budget:
            current, count = [], 0
        if new_section:
            section = heading_title(text)
        if fresh == 0 or new_section:
            title = section
        current.append(unit)
        count += size
        fresh += 1
    if fresh:
        yield _join(current), title, section
