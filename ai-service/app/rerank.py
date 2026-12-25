"""Second stage of the search: re-order the results by whether they ANSWER the question.

The first stage (the API: words + bge-m3 meaning, permissions in SQL) finds passages about the topic. A cross-encoder
(BAAI/bge-reranker-v2-m3, Apache 2.0, Arabic + English, local, CPU) reads the question together with each passage,
which tells "answers it" from "talks about the same thing" better than comparing two separate vectors.
Only re-orders what the user may already see: it cannot add a document.
"""
import logging
import threading
import time

from . import config
from .levels import _CHUNK_HEADER

log = logging.getLogger("uvicorn.error")
_model = None
_running = 0                 # reranks in progress (several users at once share one CPU)
_lock = threading.Lock()


def enabled() -> bool:
    return config.RERANKER not in ("", "none")


def _load():
    global _model
    if _model is None:
        from sentence_transformers import CrossEncoder
        _model = CrossEncoder("BAAI/" + config.RERANKER, max_length=config.RERANK_TOKENS,
                              device=config.device(), model_kwargs=config.model_kwargs())
        log.info("reranker loaded on %s", config.device())
    return _model


def scores(question: str, hits: list[dict]) -> list[float]:
    passages = [_CHUNK_HEADER.sub("", h.get("text") or "") for h in hits]
    return [float(s) for s in _load().predict([(question, p) for p in passages], batch_size=8)]


FUSION_K = 10               # rank fusion: 1/(K + place). Small K: the first places weigh more


def fuse(*orders: list[dict]) -> list[dict]:
    """One order from several (reciprocal rank fusion): every passage gets 1/(K + its place) from each order.
    A passage that both the search and the reranker put high wins; a passage that only one of them liked by
    mistake drops. Passages are told apart by chunkId (or documentId + text)."""
    def key(h):
        return h.get("chunkId") or (h.get("documentId"), (h.get("text") or "")[:80])
    score, first = {}, {}
    for o in orders:
        for place, h in enumerate(o, 1):
            score[key(h)] = score.get(key(h), 0.0) + 1.0 / (FUSION_K + place)
            first.setdefault(key(h), h)
    return [first[k] for k in sorted(score, key=lambda k: -score[k])]


def order(question: str, hits: list[dict], busy: bool = False) -> list[dict]:
    """hits, best answer first. Only the first config.RERANK_TOP are re-read; the rest keep the search order.

    Light by design (CPU, no large GPU): skipped when the machine is already busy (busy=True: an LLM answer is being
    written, or another rerank is running), so under load the system answers at the speed of the plain search.
    Unchanged when the reranker is off or fails (never fails the user)."""
    global _running
    if not enabled() or len(hits) < 2:
        return hits
    with _lock:
        if config.RERANK_SKIP_WHEN_BUSY and (busy or _running > 0):
            log.info("rerank skipped: busy")
            return hits
        _running += 1
    head, tail = hits[:config.RERANK_TOP], hits[config.RERANK_TOP:]
    started = time.perf_counter()
    try:
        s = scores(question, head)
    except Exception as error:
        log.warning("rerank skipped: %s", error)
        return hits
    finally:
        with _lock:
            _running -= 1
    log.info("rerank %d passages in %.1fs", len(head), time.perf_counter() - started)
    reranked = [h for _, h in sorted(zip(s, head), key=lambda pair: -pair[0])]
    return (fuse(head, reranked) if config.RERANK_MODE == "fuse" else reranked) + tail
