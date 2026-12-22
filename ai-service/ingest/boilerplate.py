# ai-service/ingest/boilerplate.py
"""Lines that stand on almost every document: the name of the institute, the "test data" notice, the footer.

They say nothing about what a document is about, but every short document holds them, so the
vectors of the first chunks all lean the same way and a question about one document finds
the others too. In the dummy data these lines are about a quarter of the words of a document.

How it works:
  1. count, per line, how many documents hold it (find);
  2. a line held by a tenth of the documents or more is boilerplate;
  3. the text sent to the embedding model has these lines cut out (for_embedding);
  4. the text saved in chunks.text stays whole, so the answer and the quotes still show it.

Only functions on plain strings: no database, no model.
"""
from __future__ import annotations

import os
import re
import unicodedata

MIN_SHARE = float(os.getenv("BOILERPLATE_MIN_SHARE", "0.10"))   # of the documents
MIN_DOCUMENTS = 5     # a line held by fewer documents is content
MIN_CORPUS = 20       # with fewer documents there is no telling a header from content
MIN_WORDS = 3         # a one- or two-word line ("Total", "Page 1") is never cut
KEEP_WORDS = 3        # a chunk is not cut down to less than this

MARKS = re.compile("[\u064b-\u065f\u0670]")


def is_marker(line: str) -> bool:
    """The metadata line "[title | dept | ...]" and the "§ section" line belong to one document."""
    line = line.strip()
    return (line.startswith("[") and line.endswith("]")) or line.startswith("§")


def line_key(line: str) -> str:
    """The line without marks, extra spaces or capitals, so the same line is found twice."""
    line = MARKS.sub("", unicodedata.normalize("NFKC", line))
    line = re.sub(r"\s*([:.،؛])\s*", r"\1 ", line)       # "مصطنعة :لا" and "مصطنعة: لا" are one line
    return re.sub(r"\s+", " ", line).strip().casefold()


def find(documents: list[list[str]], min_share: float = MIN_SHARE) -> set[str]:
    """The keys of the lines that are boilerplate. documents = the chunk texts of each document."""
    if len(documents) < MIN_CORPUS:
        return set()
    held: dict[str, int] = {}
    for texts in documents:
        keys = {line_key(line) for text in texts for line in text.split("\n") if not is_marker(line)}
        for key in keys:
            if len(key.split()) >= MIN_WORDS:
                held[key] = held.get(key, 0) + 1
    needed = max(MIN_DOCUMENTS, min_share * len(documents))
    return {key for key, count in held.items() if count >= needed}


def for_embedding(text: str, boilerplate: set[str]) -> str:
    """The chunk text without the boilerplate lines. The text itself is not changed."""
    if not boilerplate:
        return text
    lines = [line for line in text.split("\n")
             if is_marker(line) or line_key(line) not in boilerplate]
    kept = "\n".join(lines)
    body = [line for line in lines if not is_marker(line)]
    if sum(len(line.split()) for line in body) < KEEP_WORDS:
        return text          # a chunk that is only boilerplate is embedded as it is, not empty
    return kept
