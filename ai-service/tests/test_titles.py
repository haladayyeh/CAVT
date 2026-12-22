import asyncio

from app import agent, llm
from app.schemas import ChatRequest
from app.titles import title_query


def test_titles_and_references_are_looked_up():
    assert title_query("OUT/2026/0029") == "OUT/2026/0029"
    assert title_query("شو الكتاب out/2026/0029؟") == "OUT/2026/0029"
    assert title_query("إجراء المشتريات") == "إجراء المشتريات"
    assert title_query("بدي ملف سياسة الدوام والحضور") == "سياسة الدوام والحضور"
    assert title_query("show the IT Operations Manual") == "IT Operations Manual"


def test_questions_and_sentences_are_not():
    assert title_query("قديش مسموحلي اغيب؟") is None
    assert title_query("شو الخطة ازا وقعت السيرفرات كلها؟") is None
    assert title_query("بدي منحه كيف بقدم؟") is None
    assert title_query("بدي اعرف قديش راتب مدير المشتريات") is None
    assert title_query("How many leave days do I have this year?") is None


def chat(monkeypatch, message, rows, search_hits=(), total=None):
    agent._cache.clear()
    asked = []

    class FakeTools:
        def __init__(self, jwt): pass
        async def find_titles(self, term, page_size=10):
            asked.append(term)
            return {"total": total or len(rows), "rows": rows}
        async def search(self, *a, **k): return list(search_hits)
        async def followups(self, *a, **k): return []
        async def versions(self, doc_id): return []
        async def aclose(self): pass
    monkeypatch.setattr(agent, "ApiTools", FakeTools)
    monkeypatch.setattr(llm, "available", lambda: False)
    r = asyncio.run(agent.run(ChatRequest(message=message, username="u", role="staff"), "jwt"))
    return r, asked


def test_a_title_lists_every_version_the_user_may_open(monkeypatch):
    rows = [{"id": "d03", "title": "إجراء المشتريات (إصدار 3)", "status": "approved", "docDate": "2026-05-01"},
            {"id": "d04", "title": "إجراء المشتريات (إصدار 4)", "status": "draft", "docDate": "2026-09-01"}]
    r, asked = chat(monkeypatch, "إجراء المشتريات", rows)
    assert asked == ["إجراء المشتريات"]
    assert [c.documentId for c in r.citations] == ["d03", "d04"] and "2" in r.answer.splitlines()[0]
    assert "superseded_source" in r.flags              # a draft is in the list: the usual warning


def test_a_reference_number_finds_the_letter(monkeypatch):
    rows = [{"id": "d09", "title": "اتفاقية تعاون مع الشريك X", "status": "approved", "externalRef": "OUT/2026/0029"}]
    r, _ = chat(monkeypatch, "OUT/2026/0029", rows)
    assert "OUT/2026/0029" in r.answer and r.citations[0].documentId == "d09"


def test_no_matching_title_answers_as_before(monkeypatch):
    r, asked = chat(monkeypatch, "الخوذ ناقصه بورشة اللحام", [])
    assert asked and r.flags == ["no_evidence"]          # nothing found by title, nothing by search: uniform reply


def test_more_than_shown_points_to_the_explorer(monkeypatch):
    rows = [{"id": f"d{i}", "title": f"عرض سعر {i}", "status": "approved"} for i in range(10)]
    r, _ = chat(monkeypatch, "عرض سعر", rows, total=14)
    assert len(r.citations) == 10 and "4" in r.answer.splitlines()[-1]   # "4 more: see the Document Explorer"
