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


def terms(question: str) -> list[str]:
    return [w for w in expand(question).split() if w not in STOP and len(w) > 1]


def split_sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!؟?])\s+|\n+", text or "") if len(s.strip()) > 15]


def _coverage(q_terms: list[str], sentence: str) -> float:
    words = normalize(sentence).split()
    if not q_terms or not words:
        return 0.0
    hits = sum(max((fuzz.ratio(w, x) for x in words), default=0) >= 80 for w in q_terms)
    return hits / len(q_terms)


def best_sentences(question: str, hits: list[dict], k: int = 2) -> list[dict]:
    """Best sentences across the passages. Each: {coverage, sentence, hit_index}. Sorted best first."""
    q = terms(question)
    scored = []
    for i, h in enumerate(hits):
        for s in split_sentences(h.get("text", "")):
            scored.append({"coverage": _coverage(q, s), "sentence": s, "hit_index": i})
    scored.sort(key=lambda x: (x["coverage"], -x["hit_index"]), reverse=True)
    return scored[:k]


def _numbers(sentence: str) -> set[str]:
    return {n for n in _NUM.findall(normalize(sentence)) if len(n) > 1 and not _YEAR.match(n)}


def detect_conflict(question: str, hits: list[dict]) -> list[int] | None:
    """Two different non-superseded documents whose best sentences talk about the question
    but give different numbers -> conflict. Returns the two hit indexes, or None."""
    q = terms(question)
    per_doc: dict[str, tuple[float, set[str], int]] = {}
    for i, h in enumerate(hits[:6]):
        if h.get("status") in ("superseded", "draft"):
            continue
        for s in split_sentences(h.get("text", "")):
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


def choose_level(question: str, hits: list[dict], llm_available: bool) -> tuple[int, str]:
    """(level, reason). The user never sees this; it only decides how much work to do."""
    q = normalize(question)
    if _FOLLOWUP.search(q):
        return 0, "followups"
    if _FILE_ASK.search(q):
        return 0, "documents"
    if not hits:
        return 0, "no_evidence"
    if llm_available and (_EXPLAIN.search(q) or detect_conflict(question, hits)):
        return 2, "needs_synthesis"
    best = best_sentences(question, hits, k=1)
    if best and best[0]["coverage"] >= 0.5:
        return 1, "clear_sentence"
    return (2, "weak_match") if llm_available else (1, "weak_match")
