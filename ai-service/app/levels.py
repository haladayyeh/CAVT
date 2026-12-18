"""Intelligence on demand": every question gets the lightest answer level that is enough.

Level 0  search + rules : list of documents (with page and snippet), follow-ups.        No LLM.
Level 1  extractive     : the exact sentence from the best document, with its citation. No LLM.
Level 2  written answer : the local LLM writes an answer from the top passages.         LLM on CPU.

Most questions end at level 0 or 1, so the system stays fast and needs no GPU.
"""
import re

from rapidfuzz import fuzz

from .dialect import expand
from .normalize import normalize

STOP = set("شو ما ماذا هو هي في من على علي عن الى الي اللي بدي اريد قديش كم كيف وين اين ايمتا متي هل او و ال "
           "the a an of to in on for is are what which who how when where do does did please".split())

_FOLLOWUP = re.compile(r"(ما انرد|ما حدا رد|لسا ما|بدها متابعه|بدو متابعه|متابع|معلق|pending|follow ?up|no reply|unanswered)")
_FILE_ASK = re.compile(r"^(بدي|اريد|وين|اين|find|show|open)\b.*\b(ال)?(ملف|كتاب|وثيقه|نموذج|دليل|تقرير|document|file|letter|form)")
_EXPLAIN = re.compile(r"(اشرح|لخص|قارن|ليش|لماذا|اتفقنا|اتفاق|ملخص|الفرق|explain|summar|compare|why|agreed|difference)")
_NUM = re.compile(r"\d[\d,]*\d|\d")
_YEAR = re.compile(r"^(19|20)\d\d$")

# Relevance gate (docs/ai-team.md "Relevance gate"). It is only a cheap PRE-FILTER for clearly unrelated results:
# when something might be relevant, the local LLM reads the passages and answers NO_EVIDENCE if they do not answer.
# Access control does not depend on it: forbidden documents never reach the AI (filtered in SQL).
# Words and meaning alone cannot separate "related" from "answers it" (measured: a question with an answer scored
# 0.303, a forbidden one 0.308), so the floor is low and set on BOTH question sets, old and current users.
MIN_COVERAGE = 0.25          # share of the question's words in the best sentence
MIN_SIMILARITY = 0.35        # cosine(question, best result) with bge-m3
CLEAR_COVERAGE = 0.5         # one sentence is enough (level 1, no LLM)
MIN_SENTENCE_WORDS = 3


_TRAILING_PUNCT = re.compile(r"[؟?!.,،؛:]+$")


def terms(question: str) -> list[str]:
    words = (_TRAILING_PUNCT.sub("", w) for w in expand(question).split())   # "الصباحي؟" -> "الصباحي"
    return [w for w in words if w not in STOP and len(w) > 1]


def split_sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!؟?])\s+|\n+", text or "") if len(s.strip()) > 15]


def _coverage(q_terms: list[str], sentence: str) -> float:
    words = normalize(sentence).split()
    if not q_terms or not words:
        return 0.0
    hits = sum(max((fuzz.ratio(w, x) for x in words), default=0) >= 80 for w in q_terms)
    return hits / len(q_terms)


def boilerplate(hits: list[dict]) -> set[str]:
    """Sentences repeated in two or more different documents of the results (letterhead, "synthetic data" notice,
    signature lines...). They never answer a question, so they are never shown as an answer."""
    seen: dict[str, set[str]] = {}
    for h in hits:
        for s in split_sentences(h.get("text", "")):
            seen.setdefault(normalize(s), set()).add(h.get("documentId"))
    return {s for s, docs in seen.items() if len(docs) > 1}


def candidate_sentences(hit: dict, skip: set[str]) -> list[str]:
    return [s for s in split_sentences(hit.get("text", ""))
            if len(s.split()) >= MIN_SENTENCE_WORDS and normalize(s) not in skip]


def best_sentences(question: str, hits: list[dict], k: int = 2, skip: set[str] | None = None) -> list[dict]:
    """Best sentences across the passages. Each: {coverage, sentence, hit_index}. Sorted best first.
    Boilerplate (see boilerplate()) is skipped; pass skip= when scoring a subset of the results."""
    q = terms(question)
    skip = boilerplate(hits) if skip is None else skip
    scored = []
    for i, h in enumerate(hits):
        for s in candidate_sentences(h, skip):
            scored.append({"coverage": _coverage(q, s), "sentence": s, "hit_index": i})
    scored.sort(key=lambda x: (x["coverage"], -x["hit_index"]), reverse=True)
    return scored[:k]


def _numbers(sentence: str) -> set[str]:
    return {n for n in _NUM.findall(normalize(sentence)) if len(n) > 1 and not _YEAR.match(n)}


def detect_conflict(question: str, hits: list[dict]) -> list[int] | None:
    """Two different non-superseded documents whose best sentences talk about the question
    but give different numbers -> conflict. Returns the two hit indexes, or None."""
    q = terms(question)
    skip = boilerplate(hits)
    per_doc: dict[str, tuple[float, set[str], int]] = {}
    for i, h in enumerate(hits[:6]):
        if h.get("status") in ("superseded", "draft"):
            continue
        for s in candidate_sentences(h, skip):
            cov, nums = _coverage(q, s), _numbers(s)
            if cov >= 0.34 and nums:
                doc = h["documentId"]
                if doc not in per_doc or cov > per_doc[doc][0]:
                    per_doc[doc] = (cov, nums, i)
    docs = list(per_doc.values())
    for a in range(len(docs)):
        for b in range(a + 1, len(docs)):
            if docs[a][1].isdisjoint(docs[b][1]):
                return [docs[a][2], docs[b][2]]
    return None


def choose_level(question: str, hits: list[dict], llm_available: bool,
                 similarity=None) -> tuple[int, str]:
    """(level, reason). The user never sees this; it only decides how much work to do.
    similarity: optional zero-argument function -> cosine(question, best result). Only called when the words
    alone are not enough, because it costs one embedding on CPU."""
    q = normalize(question)
    if _FOLLOWUP.search(q):
        return 0, "followups"
    if _FILE_ASK.search(q):
        return 0, "documents"
    if not hits:
        return 0, "no_evidence"
    best = best_sentences(question, hits, k=1)
    coverage = best[0]["coverage"] if best else 0.0
    explain = bool(_EXPLAIN.search(q))
    if coverage < MIN_COVERAGE:
        sim = similarity() if similarity else None
        if sim is None or sim < MIN_SIMILARITY:
            return 0, "no_evidence"                  # nothing in the results is about the question
        # same meaning, different words (other language, dialect): no sentence to quote
        return (2, "semantic_match") if llm_available else (0, "semantic_match")
    if llm_available and (explain or detect_conflict(question, hits)):
        return 2, "needs_synthesis"
    if coverage >= CLEAR_COVERAGE:
        return 1, "clear_sentence"
    # related, but no single sentence answers it: the LLM writes it, or (no LLM) the closest documents are listed
    return (2, "weak_match") if llm_available else (0, "weak_match")
