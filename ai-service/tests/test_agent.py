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


VERSIONS: dict = {}


def ask(monkeypatch, question, hits, llm_answer=None, clear_cache=True):
    if clear_cache:
        agent._cache.clear()

    class FakeTools:
        def __init__(self, jwt): pass
        async def search(self, *a, **k): return hits
        async def followups(self, *a, **k): return []
        async def versions(self, doc_id): return VERSIONS.get(doc_id, [])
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
    agent._cache.clear()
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


def test_latest_approved_version_and_newer_draft(monkeypatch):
    fam = [{"id": "d03", "title": "إجراء المشتريات (إصدار 4)", "status": "draft", "versionLabel": "v4", "docDate": "2026-11-01"},
           {"id": "d01", "title": "إجراء المشتريات (إصدار 3)", "status": "approved", "versionLabel": "v3", "docDate": "2026-03-01"},
           {"id": "d02", "title": "إجراء المشتريات (إصدار 2)", "status": "superseded", "versionLabel": "v2", "docDate": "2025-01-10"}]
    VERSIONS.clear(); VERSIONS.update({"d02": fam})
    try:
        r = ask(monkeypatch, "شو آخر اجرا معتمد للمشتريات؟", [D02, D01])
    finally:
        VERSIONS.clear()
    assert [c.documentId for c in r.citations] == ["d01"]
    assert "إصدار 3" in r.answer and "إصدار 4" in r.answer and "مش معتمد" in r.answer
    assert "إصدار 2)" not in r.answer


def test_not_a_version_question_keeps_normal_flow(monkeypatch):
    VERSIONS.clear()
    r = ask(monkeypatch, "قديش بقدر رئيس القسم يوافق عالمشتريات؟", [D01])
    assert "3,000" in r.answer


def test_no_evidence_written_in_words_about_the_sources():
    from app.agent import _says_no_evidence
    assert _says_no_evidence("لا توجد نتائج تدقيق في المصادر المرفقة، حيث يتناول التقرير فقط ...")
    assert _says_no_evidence("There is no audit result in the provided sources.")
    assert not _says_no_evidence("لا يوجد حد أدنى للشراء المباشر حتى 500 دينار [1].")
    assert not _says_no_evidence("يمنع دخول الهاتف. لا توجد معلومات في المصادر عن عقوبة محددة [1].")


def test_conflict_note_names_both_sources():
    from app.agent import _conflict_note
    hits = [{"documentId": "a"}, {"documentId": "b"}, {"documentId": "c"}]
    assert "[1] and [3]" in _conflict_note([0, 2], hits, hits)
    assert _conflict_note(None, hits, hits) == ""


def test_current_version_quoted_before_an_old_one(monkeypatch):
    old = {**D01, "documentId": "d00", "title": "إجراء المشتريات (إصدار 1)", "status": "superseded",
           "text": HEADER + "الصلاحيات المالية: يحق لرئيس القسم الموافقة على مشتريات حتى 2,000 دينار أردني."}
    r = ask(monkeypatch, "قديش بقدر رئيس القسم يوافق عالمشتريات؟", [old, D01])
    assert "3,000" in r.answer and "2,000" not in r.answer
    assert [c.documentId for c in r.citations] == ["d01"]


def test_a_draft_alone_is_still_quoted(monkeypatch):
    draft = {"documentId": "s1", "title": "جدول الدورات للربع الأول 2027", "status": "draft",
             "text": HEADER + "جدول الدورات للربع الأول 2027: تبدأ دورة السلامة المهنية في 2027-01-10."}
    r = ask(monkeypatch, "جدول دورات الربع الاول", [draft, D30])
    assert [c.documentId for c in r.citations] == ["s1"]


def test_same_question_same_sources_reuses_the_answer(monkeypatch):
    q = "اشرح صلاحيات رئيس القسم بالمشتريات"
    first = ask(monkeypatch, q, [D01, D30], llm_answer="يحق لرئيس القسم الموافقة حتى 3,000 دينار [1]")
    # second user, same sources: the LLM is not asked again (its new text would differ)
    second = ask(monkeypatch, q, [D01, D30], llm_answer="نص آخر لن يظهر", clear_cache=False)
    assert second.answer == first.answer


def test_other_sources_never_reuse_an_answer(monkeypatch):
    # a user who sees different passages (other permissions) gets a key of his own
    k1 = agent._cache_key("سؤال", [D01], "")
    k2 = agent._cache_key("سؤال", [D30], "")
    assert k1 != k2


def test_busy_llm_gives_the_exact_quote_at_once(monkeypatch):
    agent._cache.clear()
    monkeypatch.setattr(agent, "_llm_busy", agent.config.LLM_MAX_BUSY)
    r = ask(monkeypatch, "اشرح صلاحيات رئيس القسم بالمشتريات", [D01, D30], llm_answer="لن يُستخدم")
    assert "3,000" in r.answer and "لن يُستخدم" not in r.answer
    agent._cache.clear()
