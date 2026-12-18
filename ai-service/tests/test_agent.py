"""The agent end to end, with a fake API (no Docker, no Ollama)."""
import asyncio

from app import agent, llm
from app.schemas import ChatRequest

HEADER = "المؤسسة التجريبية للتدريب التقني\nبيانات اختبار مصطنعة: لا تمثل أي جهة أو شخص حقيقي\n"
D01 = {"documentId": "d01", "title": "إجراء المشتريات (إصدار 3)", "status": "approved", "page": 2,
       "text": HEADER + "الصلاحيات المالية: يحق لرئيس القسم الموافقة على مشتريات حتى 3,000 دينار أردني."}
D02 = {**D01, "documentId": "d02", "title": "إجراء المشتريات (إصدار 2)", "status": "superseded",
       "text": HEADER + "الأرشيف: نسخة قديمة من الإجراء."}
D30 = {"documentId": "d30", "title": "سياسة الدوام والحضور", "status": "approved",
       "text": HEADER + "يُسمح بتأخير صباحي لا يتجاوز 15 دقيقة، ثلاث مرات في الشهر."}


def ask(monkeypatch, question, hits, llm_answer=None):
    class FakeTools:
        def __init__(self, jwt): pass
        async def search(self, *a, **k): return hits
        async def followups(self, *a, **k): return []
        async def aclose(self): pass
    monkeypatch.setattr(agent, "ApiTools", FakeTools)
    monkeypatch.setattr(llm, "available", lambda: llm_answer is not None)
    async def fake_complete(system, messages): return llm_answer
    monkeypatch.setattr(llm, "complete", fake_complete)
    req = ChatRequest(message=question, username="u", role="staff")
    return asyncio.run(agent.run(req, "jwt"))


def test_flags_only_for_cited_sources(monkeypatch):
    # v2 (superseded) is in the results but not cited: no "draft or superseded" warning
    r = ask(monkeypatch, "قديش بقدر رئيس القسم يوافق عالمشتريات؟", [D01, D02])
    assert "3,000" in r.answer and [c.documentId for c in r.citations] == ["d01"]
    assert "superseded_source" not in r.flags


def test_no_evidence_is_uniform(monkeypatch):
    r = ask(monkeypatch, "بدي اعرف قديش راتب مدير المشتريات", [D30])
    assert r.flags == ["no_evidence"] and r.citations == []
    assert r.answer == ask(monkeypatch, "بدي اعرف قديش راتب مدير المشتريات", []).answer


def test_letterhead_never_quoted(monkeypatch):
    r = ask(monkeypatch, "قديش بقدر رئيس القسم يوافق عالمشتريات؟", [D30, D01])
    assert "المؤسسة التجريبية" not in r.answer


def test_llm_gets_short_excerpts_without_letterhead(monkeypatch):
    seen = {}

    async def spy(system, messages):
        seen["prompt"] = messages[-1]["content"]
        return "يحق لرئيس القسم الموافقة حتى 3,000 دينار [1]"

    r = ask(monkeypatch, "اشرح صلاحيات رئيس القسم بالمشتريات", [D01, D30], llm_answer="unused")
    monkeypatch.setattr(llm, "complete", spy)
    r = asyncio.run(agent.run(ChatRequest(message="اشرح صلاحيات رئيس القسم بالمشتريات", username="u", role="staff"), "jwt"))
    assert "3,000" in r.answer and "unverified_numbers" not in r.flags
    assert "المؤسسة التجريبية" not in seen["prompt"]
    assert seen["prompt"].count("[") <= agent.LLM_SOURCES


def test_invented_number_is_flagged(monkeypatch):
    r = ask(monkeypatch, "اشرح صلاحيات رئيس القسم بالمشتريات", [D01], llm_answer="الحد 5,000 دينار [1]")
    assert "unverified_numbers" in r.flags


def test_llm_no_evidence_becomes_the_uniform_answer(monkeypatch):
    q = "اشرح شو بصير براتب مدير المشتريات"
    uniform = ask(monkeypatch, "بدي اعرف قديش راتب مدير المشتريات", []).answer
    for llm_text in ("NO_EVIDENCE", "لا توجد معلومات في المصادر المرفقة حول راتب مدير المشتريات [1]"):
        r = ask(monkeypatch, q, [D01], llm_answer=llm_text)
        assert r.answer == uniform and r.flags == ["no_evidence"] and r.citations == []


def test_normal_llm_answer_is_kept(monkeypatch):
    r = ask(monkeypatch, "اشرح صلاحيات رئيس القسم بالمشتريات", [D01], llm_answer="يحق لرئيس القسم حتى 3,000 دينار [1]")
    assert "3,000" in r.answer and r.citations
