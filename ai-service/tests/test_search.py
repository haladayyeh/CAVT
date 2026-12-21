import asyncio

from app import config, search


def hit(i, doc="d"):
    return {"chunkId": i, "documentId": doc, "text": f"t{i}"}


def test_meaning_counts_more_than_keywords():
    keyword = [hit(1), hit(2), hit(3)]          # the manual: many common words
    meaning = [hit(3), hit(4)]                  # the passage that answers
    order = [h["chunkId"] for h in search.fuse(keyword, meaning, weight=2)]
    assert order[:2] == [3, 4]                  # in both lists first, then meaning's second beats keyword's first


def test_equal_weight_is_the_apis_mix():
    order = [h["chunkId"] for h in search.fuse([hit(1), hit(2)], [hit(2), hit(1)], weight=1)]
    assert sorted(order) == [1, 2] and len(order) == 2     # same chunk never twice


class FakeTools:
    def __init__(self):
        self.calls = []

    async def search(self, query, embedding=None, top_k=8, **k):
        self.calls.append((query, embedding is not None, top_k))
        if embedding is None:
            return [hit(1), hit(2)]
        if query == search.NO_WORDS:
            return [hit(9)]
        return [hit(5)]


def test_weight_one_is_one_call_as_before(monkeypatch):
    monkeypatch.setattr(config, "MEANING_WEIGHT", 1.0)
    tools = FakeTools()
    hits = asyncio.run(search.find(tools, "قديش مسموحلي اغيب؟", [0.1], 8))
    assert [h["chunkId"] for h in hits] == [5] and len(tools.calls) == 1


def test_meaning_mode_asks_both_lists_through_the_api(monkeypatch):
    monkeypatch.setattr(config, "MEANING_WEIGHT", 2.0)
    tools = FakeTools()
    hits = asyncio.run(search.find(tools, "قديش مسموحلي اغيب؟", [0.1], 8))
    assert hits[0]["chunkId"] == 9                                  # the meaning list's first wins
    assert {(q == search.NO_WORDS, vec) for q, vec, _ in tools.calls} == {(False, False), (True, True)}


def test_a_failing_list_falls_back_to_the_apis_mix(monkeypatch):
    monkeypatch.setattr(config, "MEANING_WEIGHT", 2.0)

    class Broken(FakeTools):
        async def search(self, query, embedding=None, top_k=8, **k):
            if query == search.NO_WORDS:
                raise RuntimeError("api")
            return await super().search(query, embedding, top_k)

    hits = asyncio.run(search.find(Broken(), "سؤال", [0.1], 8))
    assert [h["chunkId"] for h in hits] == [5]
