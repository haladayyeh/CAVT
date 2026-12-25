"""Reranker order, with a fake cross-encoder (no model download in tests)."""
from app import config, rerank


class FakeModel:
    def predict(self, pairs, batch_size=8):
        return [1.0 if "التعافي" in passage else 0.0 for _, passage in pairs]


def test_answering_passage_goes_first(monkeypatch):
    monkeypatch.setattr(config, "RERANKER", "bge-reranker-v2-m3")
    monkeypatch.setattr(config, "RERANK_MODE", "only")
    monkeypatch.setattr(rerank, "_model", FakeModel())
    hits = [{"documentId": "it", "text": "[IT Manual | IT | approved | v1 | -]\nمراقبة السيرفرات يوميا."},
            {"documentId": "drp", "text": "خطة التعافي من الكوارث: تشغيل الموقع البديل خلال 4 ساعات."}]
    assert [h["documentId"] for h in rerank.order("شو الخطة ازا وقعت السيرفرات", hits)] == ["drp", "it"]


def test_off_or_broken_reranker_keeps_the_order(monkeypatch):
    hits = [{"documentId": "a", "text": "x"}, {"documentId": "b", "text": "y"}]
    monkeypatch.setattr(config, "RERANKER", "none")
    assert rerank.order("q", hits) == hits

    class Broken:
        def predict(self, *a, **k): raise RuntimeError("no model")
    monkeypatch.setattr(config, "RERANKER", "bge-reranker-v2-m3")
    monkeypatch.setattr(rerank, "_model", Broken())
    assert rerank.order("q", hits) == hits


def test_fusion_keeps_what_both_like_and_drops_a_single_mistake():
    a, b, c = ({"chunkId": i, "documentId": d} for i, d in ((1, "a"), (2, "b"), (3, "c")))
    search = [a, b, c]          # the search liked a
    reranker = [c, a, b]        # the reranker liked c, and still ranks a well
    assert [h["chunkId"] for h in rerank.fuse(search, reranker)] == [1, 3, 2]


def test_fuse_mode_is_used_by_order(monkeypatch):
    monkeypatch.setattr(config, "RERANKER", "bge-reranker-v2-m3")
    monkeypatch.setattr(config, "RERANK_MODE", "fuse")
    monkeypatch.setattr(rerank, "_model", FakeModel())
    hits = [{"chunkId": 1, "documentId": "it", "text": "مراقبة السيرفرات يوميا."},
            {"chunkId": 2, "documentId": "x", "text": "شي ثاني."},
            {"chunkId": 3, "documentId": "drp", "text": "خطة التعافي من الكوارث."}]
    assert [h["documentId"] for h in rerank.order("وقعت السيرفرات", hits)][0] in ("it", "drp")


def test_busy_machine_skips_the_reranker(monkeypatch):
    monkeypatch.setattr(config, "RERANKER", "bge-reranker-v2-m3")
    monkeypatch.setattr(config, "RERANK_MODE", "only")
    monkeypatch.setattr(config, "RERANK_SKIP_WHEN_BUSY", True)   # the CPU setting; docker-compose.gpu.yml turns it off
    monkeypatch.setattr(rerank, "_model", FakeModel())
    hits = [{"documentId": "it", "text": "مراقبة السيرفرات يوميا."},
            {"documentId": "drp", "text": "خطة التعافي من الكوارث."}]
    assert rerank.order("وقعت السيرفرات", hits, busy=True) == hits          # LLM busy: search order, at once
    assert [h["documentId"] for h in rerank.order("وقعت السيرفرات", hits)][0] == "drp"


def test_only_the_first_results_are_reread(monkeypatch):
    monkeypatch.setattr(config, "RERANKER", "bge-reranker-v2-m3")
    monkeypatch.setattr(config, "RERANK_MODE", "only")
    monkeypatch.setattr(config, "RERANK_TOP", 2)
    monkeypatch.setattr(rerank, "_model", FakeModel())
    hits = [{"documentId": "a", "text": "x"}, {"documentId": "b", "text": "خطة التعافي"},
            {"documentId": "c", "text": "خطة التعافي أيضا"}]
    assert [h["documentId"] for h in rerank.order("q", hits)] == ["b", "a", "c"]
