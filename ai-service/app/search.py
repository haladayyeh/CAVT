"""Find the passages for a question, by MEANING first.

The API's search (/internal/search) mixes two lists with equal weight (Reciprocal Rank Fusion, K=60):
  * keyword search: any word of the question (OR), ranked by how often the words appear -> long manuals full of
    common words ("الدوام", "الموظف") win even when they do not answer;
  * meaning search: bge-m3 vector of the whole question against each passage (Arabic <-> English, dialect).
With MEANING_WEIGHT > 1 the agent asks the API for the two lists separately (same permission filter in SQL, same
API) and fuses them here, the meaning list counting MEANING_WEIGHT times more. Keywords still help (names, numbers,
reference codes), they just no longer decide alone.
MEANING_WEIGHT = 1 (or 0) keeps the API's own order: one call, exactly as before.
"""
from . import config
from . import levels

K = 60                   # same constant as the API's fusion
NO_WORDS = "."           # a query with no searchable word: the API then returns the meaning list only
LIST_SIZE = 20           # each list, before fusing


def key(hit: dict):
    return hit.get("chunkId") or (hit.get("documentId"), hit.get("page"), (hit.get("text") or "")[:80])


def fuse(keyword: list[dict], meaning: list[dict], weight: float) -> list[dict]:
    scores: dict = {}
    first: dict = {}
    for w, hits in ((1.0, keyword), (weight, meaning)):
        for i, h in enumerate(hits):
            k = key(h)
            first.setdefault(k, h)
            scores[k] = scores.get(k, 0.0) + w / (K + i + 1)
    return [first[c] for c in sorted(scores, key=lambda c: -scores[c])]


async def find(tools, question: str, query_vec: list[float] | None, top_k: int) -> list[dict]:
    weight = config.MEANING_WEIGHT
    if weight <= 1 or query_vec is None:
        return await tools.search(levels.keywords(question), embedding=query_vec, top_k=top_k)
    try:
        keyword = await tools.search(levels.keywords(question), embedding=None, top_k=LIST_SIZE)
        meaning = await tools.search(NO_WORDS, embedding=query_vec, top_k=LIST_SIZE)
    except Exception:            # never fail a question over the search mode: the API's own mix
        return await tools.search(levels.keywords(question), embedding=query_vec, top_k=top_k)
    return fuse(keyword, meaning, weight)[:top_k]


async def meaning(tools, query_vec: list[float] | None, k: int) -> list[dict]:
    """The passages closest in MEANING alone (bge-m3), through the same API and permission filter. Strong where
    keywords fail (another language, dialect, a short letter next to a long manual of common words), weak on rare
    exact words, so the agent uses it as a SECOND eye (extra sources for the LLM), never instead of the mix.
    [] when there is no vector or the call fails."""
    if query_vec is None or k <= 0:
        return []
    try:
        return await tools.search(NO_WORDS, embedding=query_vec, top_k=k)
    except Exception:
        return []
