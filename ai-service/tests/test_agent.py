"""The agent end to end, with a fake API (no Docker, no Ollama)."""
import asyncio

import pytest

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
        agent._restated.clear()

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


# ---- two eyes and the second chance ----
D87 = {"chunkId": 87, "documentId": "d87", "title": "Disaster Recovery Plan", "status": "approved", "page": 1,
       "text": "If all servers fail, the IT team restores the systems from the daily backup within 4 hours."}


def two_eyes(monkeypatch, mix, by_meaning, answers, question="شو الخطة ازا وقعت السيرفرات كلها؟", history=(),
             choose=None):
    """Fake API: the mix and the meaning-only list differ. answers: what the LLM says, call after call."""
    agent._cache.clear()
    agent._restated.clear()
    prompts = []

    class FakeTools:
        def __init__(self, jwt): pass
        async def search(self, query, embedding=None, top_k=8, **k):
            from app import search
            return by_meaning(query) if query == search.NO_WORDS else mix(query)
        async def followups(self, *a, **k): return []
        async def versions(self, doc_id): return []
        async def aclose(self): pass
    monkeypatch.setattr(agent, "ApiTools", FakeTools)
    monkeypatch.setattr(llm, "available", lambda: True)
    # no real embeddings in tests: an English passage is "about" the question only through its meaning
    monkeypatch.setattr(agent.levels, "choose_level", lambda q, hits, *a: choose or (2, "semantic_match")
                        if choose or any(h["documentId"] == "d87" for h in hits) else (0, "no_evidence"))
    queue = list(answers)

    async def fake_complete(system, messages):
        prompts.append(messages[-1]["content"])
        return queue.pop(0) if queue else None
    monkeypatch.setattr(llm, "complete", fake_complete)
    req = ChatRequest(message=question, history=list(history), username="u", role="staff")
    return asyncio.run(agent.run(req, "jwt")), prompts


def test_the_llm_also_reads_the_best_passage_by_meaning(monkeypatch):
    from app import config as _c
    monkeypatch.setattr(_c, "BRIDGE", True)
    r, prompts = two_eyes(monkeypatch, lambda q: [D87, D30, D01, D02], lambda q: [D87, {**D87, "chunkId": 88}],
                          ["خطة التعافي عند تعطل الخوادم | disaster recovery plan if all servers fail",
                           "The IT team restores the systems within 4 hours [4]."])
    # words do not meet (semantic match): the question is restated first, then the LLM reads the mix's first 3
    # + the meaning list's first passage not already there (chunk 88); D87 is not read twice
    assert "disaster recovery plan" in prompts[1] and "Arabic | English" in prompts[1]
    assert prompts[1].count("Disaster Recovery Plan") == 2 and "[4]" in prompts[1] and "[5]" not in prompts[1]
    assert r.citations[0].documentId == "d87" and "[1]" in r.answer and "[4]" not in r.answer   # renumbered


def test_second_chance_only_when_the_first_answer_is_no_information(monkeypatch):
    # first search: nothing about servers -> the LLM says it is not in the sources; restated question finds D87
    def mix(query):
        return [D87] if "servers" in query else [D30]
    r, prompts = two_eyes(monkeypatch, mix, lambda q: [],
                          ["خطة التعافي عند تعطل الخوادم | disaster recovery plan if all servers fail",
                           "The IT team restores the systems within 4 hours [1]."])
    assert len(prompts) == 2 and "4 hours" in r.answer and "no_evidence" not in r.flags   # rewrite + answer


EARLIER = [{"role": "user", "content": "كم رسوم ساعة الميكاترونكس؟"}, {"role": "assistant", "content": "21 دينار [1]"}]


def test_second_chance_in_the_middle_of_a_conversation(monkeypatch):
    # the same complete question must not depend on what was asked before it
    def mix(query):
        return [D87] if "servers" in query else [D30]
    r, prompts = two_eyes(monkeypatch, mix, lambda q: [],
                          ["خطة التعافي عند تعطل الخوادم | disaster recovery plan if all servers fail",
                           "The IT team restores the systems within 4 hours [1]."], history=EARLIER)
    assert len(prompts) == 2 and "4 hours" in r.answer and "no_evidence" not in r.flags


FEES = {"chunkId": 4, "documentId": "l04", "title": "Student Regulations Handbook (Full Edition)",
        "status": "approved", "page": 4, "text": """[Student Regulations Handbook (Full Edition) | StudentAffairs | approved | v1 | 2026-08-20]
Article 36: Late registration ends one week after classes begin, in coordination with the relevant
department.
Program: Industrial Maintenance | Credit hours: 72 | Fee per hour (JOD): 18 | Duration: 2 years
Program: Industrial Automation | Credit hours: 76 | Fee per hour (JOD): 20 | Duration: 2 years
Program: Electrical Systems | Credit hours: 70 | Fee per hour (JOD): 18 | Duration: 2 years
Program: Mechatronics | Credit hours: 78 | Fee per hour (JOD): 21 | Duration: 2 years
Program: Occupational Safety | Credit hours: 36 | Fee per hour (JOD): 15 | Duration: 1 year
Program: Digital Skills | Credit hours: 30 | Fee per hour (JOD): 14 | Duration: 1 year
Program: Applied Cybersecurity | Credit hours: 60 | Fee per hour (JOD): 24 | Duration: 2 years"""}
ASKED_FEES = [
    ("كم رسوم ساعة الميكاترونكس؟", "كم رسوم ساعة الميكاترونكس؟ | What is the fee per hour for Mechatronics?",
     "لا توجد وثيقة معتمدة تذكر رسوم ساعة الميكاترونكس؛ الوثيقة تذكر رسوم مواد أخرى [1].", "21"),
    ("كم ساعة معتمدة ببرنامج الأمن السيبراني التطبيقي؟", "كم عدد الساعات المعتمدة؟ | How many credit hours are in the "
     "Applied Cybersecurity program?", "لا توجد وثيقة معتمدة تذكر عدد ساعات البرنامج [1].", "60")]


@pytest.mark.parametrize("new_evidence_only", [False, True])
@pytest.mark.parametrize("question, bridge, first, value", ASKED_FEES)
def test_a_table_row_cut_the_first_time_is_new_evidence(monkeypatch, question, bridge, first, value, new_evidence_only):
    from app import config
    monkeypatch.setattr(config, "BRIDGE", False)
    monkeypatch.setattr(config, "NEW_EVIDENCE_ONLY", new_evidence_only)
    r, prompts = two_eyes(monkeypatch, lambda q: [FEES], lambda q: [], [first, bridge, f"الجواب {value} [1]."],
                          question=question, history=EARLIER, choose=(2, "semantic_match"))
    row = f"{value} | Duration" if value == "21" else "Applied Cybersecurity | Credit hours: 60"
    assert row not in prompts[0] and row in prompts[2]          # cut the first time, there the second
    assert "دينار أردني" in prompts[2]                          # the table says JOD, the answer must not say another currency
    assert value in r.answer and [c.documentId for c in r.citations] == ["l04"]


def test_another_programs_number_does_not_replace_not_found(monkeypatch):
    # the second answer takes a number from a row that is not the one asked about: the first answer stands
    question, bridge, first, _ = ASKED_FEES[0]
    r, _p = two_eyes(monkeypatch, lambda q: [FEES], lambda q: [], [first, bridge, "الرسوم 18 دينار [1]."],
                     question=question, history=EARLIER, choose=(2, "semantic_match"))
    assert r.answer.startswith("لا توجد")


def test_a_follow_up_gets_no_second_chance(monkeypatch):
    # "and how long is it?" restated alone would find some other document's duration
    r, prompts = two_eyes(monkeypatch, lambda q: [D87] if "duration" in q else [D30], lambda q: [],
                          ["المدة | duration", "4 hours [1]."], question="وكم مدته؟", history=EARLIER)
    assert prompts == [] and r.flags == ["no_evidence"]


def test_an_answered_question_is_never_restated(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "BRIDGE", False)        # this test is about the second chance, not the bridge
    r, prompts = two_eyes(monkeypatch, lambda q: [D87], lambda q: [], ["The IT team restores within 4 hours [1]."])
    assert len(prompts) == 1 and "4 hours" in r.answer


def test_no_second_chance_without_time_left(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "ANSWER_DEADLINE", 10)
    def mix(query):
        return [D87] if "servers" in query else [D30]
    r, prompts = two_eyes(monkeypatch, mix, lambda q: [], ["servers restated"])
    assert prompts == [] and r.flags == ["no_evidence"]


def test_second_chance_never_answers_with_a_quote(monkeypatch):
    # the restated question finds a report whose TITLE overlaps the words: a quote of it is not an answer
    report = {"chunkId": 5, "documentId": "d05", "title": "تقرير المشتريات للربع الثالث 2026", "status": "approved",
              "text": "تقرير المشتريات للربع الثالث 2026"}
    agent._cache.clear()

    class FakeTools:
        def __init__(self, jwt): pass
        async def search(self, query, embedding=None, top_k=8, **k): return [report] if "audit" in query else []
        async def followups(self, *a, **k): return []
        async def versions(self, doc_id): return []
        async def aclose(self): pass
    monkeypatch.setattr(agent, "ApiTools", FakeTools)
    monkeypatch.setattr(llm, "available", lambda: True)
    monkeypatch.setattr(agent.levels, "choose_level",
                        lambda q, hits, *a: (1, "clear_sentence") if hits else (0, "no_evidence"))
    async def fake_complete(system, messages): return "procurement audit result"
    monkeypatch.setattr(llm, "complete", fake_complete)
    r = asyncio.run(agent.run(ChatRequest(message="شو نتيجة التدقيق عالمشتريات؟", username="u", role="staff"), "jwt"))
    assert r.flags == ["no_evidence"] and r.citations == []


def test_the_llm_saying_conflict_sets_the_flag():
    assert agent._says_conflict("هناك تناقض بين الاتفاقية ومحضر الاجتماع [1][2]")
    assert agent._says_conflict("The sources conflict: 12 months [1] vs 6 months [2].")
    assert not agent._says_conflict("لا يوجد تعارض بين المصدرين [1]")
    assert not agent._says_conflict("There is no conflict between the sources [1].")
    assert not agent._says_conflict("يحق لرئيس القسم الموافقة حتى 3,000 دينار [1]")


def test_second_chance_needs_a_document_the_llm_had_not_read(monkeypatch):
    from app import config as _c
    monkeypatch.setattr(_c, "NEW_EVIDENCE_ONLY", True)
    from app import config
    monkeypatch.setattr(config, "BRIDGE", False)        # this test is about the second chance, not the bridge
    # first time the LLM read the procurement report and said it does not answer; the restated question brings the
    # same report back and the LLM stretches it into "the audit result": rejected, the uniform answer stays
    report = {"chunkId": 7, "documentId": "d87", "title": "Procurement report Q3", "status": "approved", "page": 1,
              "text": "Total procurement in Q3 was 412,500 JOD across 63 purchase orders."}
    other_page = {**report, "chunkId": 8, "page": 2}         # same document, another passage (no cache hit)
    r, prompts = two_eyes(monkeypatch, lambda q: [other_page] if "audit" in q else [report], lambda q: [],
                          ["NO_EVIDENCE", "audit result procurement", "The audit found 412,500 JOD [1]."])
    assert len(prompts) == 3 and r.flags == ["no_evidence"]


def test_a_quote_off_the_topic_goes_to_the_llm(monkeypatch):
    from app import config, embeddings
    late = {"chunkId": 70, "documentId": "h70", "title": "Student Regulations Handbook", "status": "approved",
            "text": "Students arriving late to an exam are not allowed inside the exam hall."}
    monkeypatch.setattr(config, "EMBEDDINGS", "bge-m3")
    monkeypatch.setattr(config, "QUOTE_MIN_SIMILARITY", 0.5)
    monkeypatch.setattr(agent.levels, "choose_level", lambda *a: (1, "clear_sentence"))
    # question and quoted sentence point in different directions: similarity 0
    monkeypatch.setattr(embeddings, "embed", lambda texts: [[1.0, 0.0] if "absences" in t else [0.0, 1.0] for t in texts])
    r = ask(monkeypatch, "How many absences is a student allowed?", [late], llm_answer="NO_EVIDENCE")
    assert r.flags == ["no_evidence"]                     # the LLM read it and said it does not answer


def test_a_quote_on_the_topic_stays_a_quote(monkeypatch):
    from app import config, embeddings
    monkeypatch.setattr(config, "EMBEDDINGS", "bge-m3")
    monkeypatch.setattr(config, "QUOTE_MIN_SIMILARITY", 0.5)
    monkeypatch.setattr(embeddings, "embed", lambda texts: [[1.0, 0.0] for _ in texts])   # similarity 1
    r = ask(monkeypatch, "قديش بقدر رئيس القسم يوافق عالمشتريات؟", [D01], llm_answer="should not be used")
    assert "3,000" in r.answer and r.answer.startswith("«")


def test_the_prompt_forbids_presenting_one_document_as_another():
    # "شو نتيجة التدقيق عالمشتريات؟" once got the procurement report presented as "the audit result"
    assert "never present one document as another" in agent.SYSTEM_PROMPT



def test_citations_are_renumbered_to_the_sources_shown():
    # the LLM cited sources 4 and 2 of five; the user sees two sources, numbered 1 and 2
    assert agent._renumber("Al-Mizan won [4]. Value 87,400 [4]. Decided on 12 August [2].", [2, 4], 5) == \
        "Al-Mizan won [2]. Value 87,400 [2]. Decided on 12 August [1]."
    assert agent._renumber("text [7]", [7], 5) == "text [7]"           # never sent: left for grounding to flag


def test_the_question_is_bridged_only_when_the_words_cannot_meet():
    ar = {"text": "القرار الأول: ترسية عطاء الأجهزة المخبرية على شركة الميزان"}
    en = {"text": "The tender for laboratory equipment was awarded."}
    assert agent._needs_bridge("lab equipment tender winner", [ar, ar, ar], "weak_match")      # English on Arabic
    assert not agent._needs_bridge("مين ربح عطاء الأجهزة المخبرية؟", [ar, ar, en], "weak_match")   # same language
    assert agent._needs_bridge("شو الخطة ازا وقعت السيرفرات كلها؟", [ar], "semantic_match")       # no shared word


def test_a_slow_llm_never_turns_into_a_guessed_quote(monkeypatch):
    # weak match, the LLM times out: no quote chosen by word overlap, an honest "try again"
    report = {"chunkId": 22, "documentId": "d22", "title": "تقرير المشتريات للربع الثالث 2026", "status": "approved",
              "text": "تقرير المشتريات للربع الثالث 2026 إجمالي المشتريات 412,500 دينار عبر 63 أمر شراء."}
    monkeypatch.setattr(agent.levels, "choose_level", lambda *a: (2, "weak_match"))

    async def timeout(system, messages):
        raise TimeoutError
    r = ask(monkeypatch, "شو نتيجة التدقيق عالمشتريات؟", [report], llm_answer="unused")
    monkeypatch.setattr(llm, "complete", timeout)
    agent._cache.clear()
    r = asyncio.run(agent.run(ChatRequest(message="شو نتيجة التدقيق عالمشتريات؟", username="u", role="staff"), "jwt"))
    assert r.citations == [] and "412,500" not in r.answer and r.answer == agent._t("busy", True)


def test_every_question_ends_within_the_deadline(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "ANSWER_DEADLINE", 0.2)

    async def stuck(*a, **k):
        await asyncio.sleep(5)
    monkeypatch.setattr(agent, "_answer", stuck)
    r = asyncio.run(agent.run(ChatRequest(message="شو الخطة ازا وقعت السيرفرات كلها؟", username="u", role="staff"),
                              "jwt"))
    assert r.answer == agent._t("busy", True) and r.citations == []


def test_the_bridge_only_adds_sentences_to_an_excerpt(monkeypatch):
    # the sentence that matches the question's own words stays; the one that matches only the restated question
    # comes in too when there is room
    monkeypatch.setattr(agent, "LLM_SOURCE_CHARS", 140)
    own = "وجود الهاتف المحمول مع الطالب في قاعة الامتحان يعد غشا يستوجب إلغاء المادة."
    other = "Disaster recovery restores critical systems within four hours."
    filler = "يتم توزيع أوراق الامتحان على الطلاب بعد دخول القاعة بعشر دقائق."
    hit = {"text": f"{filler}\n{own}\n{other}"}
    question = "شو بصير ازا مسكوني ومعي تلفون بالامتحان؟ الهاتف المحمول قاعة الامتحان"
    bridge = "ماذا يحدث إذا ضبط الطالب يحمل هاتفا أثناء الامتحان | disaster recovery systems hours"
    text = agent._excerpt(question, hit, set(), bridge)
    assert own in text and other in text


def test_the_second_chance_reuses_the_bridge_instead_of_asking_the_llm_again(monkeypatch):
    agent._restated.clear()
    calls = []

    async def fake_rewrite(question):
        calls.append(question)
        return "ما خطة التعافي عند تعطل الخوادم | disaster recovery plan"
    monkeypatch.setattr(agent, "rewrite", fake_rewrite)
    first = asyncio.run(agent._restate("شو الخطة ازا وقعت السيرفرات كلها؟"))
    second = asyncio.run(agent._restate("شو الخطة ازا وقعت السيرفرات كلها؟"))
    assert first == second and len(calls) == 1


def test_the_bridge_can_be_turned_off(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "BRIDGE", False)
    r, prompts = two_eyes(monkeypatch, lambda q: [D87, D30, D01, D02], lambda q: [], ["The IT team restores [1]."])
    assert len(prompts) == 1 and "Arabic | English" not in prompts[0]


def test_where_to_file_a_report_comes_from_the_classification_guide(monkeypatch):
    agent._cache.clear()

    class FakeTools:
        def __init__(self, jwt): pass
        async def find_titles(self, term, page_size=10):
            return {"total": 1, "rows": [{"id": "d77", "title": "دليل تصنيف وحفظ الوثائق", "status": "approved"}]}
        async def search(self, *a, **k): raise AssertionError("no search needed")
        async def aclose(self): pass
    monkeypatch.setattr(agent, "ApiTools", FakeTools)
    monkeypatch.setattr(llm, "available", lambda: True)
    r = asyncio.run(agent.run(ChatRequest(message="وين لازم احط تقرير التدريب الجديد؟", username="u", role="staff"),
                              "jwt"))
    assert "SharedFolders/Training/Reports" in r.answer and "موافقة" in r.answer
    assert [c.documentId for c in r.citations] == ["d77"]


def test_second_chance_may_answer_from_a_document_already_read_when_the_rule_is_off(monkeypatch):
    # the restated question can make the LLM see the answer in a document it read the first time (the disaster
    # recovery plan for "شو الخطة ازا وقعت السيرفرات؟"); the prompt rule keeps it from relabelling documents
    from app import config
    monkeypatch.setattr(config, "NEW_EVIDENCE_ONLY", False)
    monkeypatch.setattr(config, "BRIDGE", False)
    plan = {**D87, "chunkId": 9}
    r, prompts = two_eyes(monkeypatch, lambda q: [plan], lambda q: [],
                          ["NO_EVIDENCE", "خطة التعافي عند تعطل الخوادم | disaster recovery plan",
                           "The IT team restores the systems within 4 hours [1]."])
    assert "4 hours" in r.answer and "no_evidence" not in r.flags


def test_a_slow_second_chance_leaves_the_first_no_information_answer(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "ANSWER_DEADLINE", 30)
    monkeypatch.setattr(config, "SECOND_CHANCE_MIN_SECONDS", 1)
    monkeypatch.setattr(config, "SECOND_CHANCE_MARGIN", 29.8)      # the second chance gets 0.2 s

    async def slow(*a):
        await asyncio.sleep(2)
    monkeypatch.setattr(agent, "_second_chance", slow)
    r = ask(monkeypatch, "بدي اعرف قديش راتب مدير المشتريات", [D30], llm_answer="NO_EVIDENCE")
    assert r.flags == ["no_evidence"]                     # not the "busy" reply


def test_a_title_typed_loosely_lists_that_document(monkeypatch):
    d56 = {"documentId": "d56", "title": "جدول الدورات للربع الأول 2027", "status": "draft",
           "text": HEADER + "جدول الدورات للربع الأول 2027\nالحالة: مسودة. تقترح المسودة 18 دورة."}
    other = {"documentId": "d61", "title": "ملخص الأنشطة الشهرية", "status": "approved",
             "text": HEADER + "ملخص أنشطة شهر تشرين الأول: 14 دورة قصيرة و212 مشاركا."}
    r = ask(monkeypatch, "جدول دورات الربع الاول", [other, d56])
    assert [c.documentId for c in r.citations] == ["d56"] and "جدول الدورات للربع الأول 2027" in r.answer


def test_the_no_evidence_token_after_an_answer_is_not_shown():
    assert agent._strip_stray_token("الإجازة السنوية 21 يوما [1].\nNO_EVIDENCE") == "الإجازة السنوية 21 يوما [1]."
    assert agent._strip_stray_token("NO_EVIDENCE") == "NO_EVIDENCE"


def test_an_answer_that_opens_with_no_evidence_in_other_words_counts_as_none():
    assert agent._says_no_evidence("لا توجد أدلة على رسوم برنامج الميكاترونكس؛ فالوثيقة الوحيدة هي ...")
    assert agent._says_no_evidence("No evidence of a Mechatronics fee in the sources.")
    assert not agent._says_no_evidence("الإجازة السنوية 21 يوما [1].")


def test_a_not_found_written_in_other_words_gets_a_second_look(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "BRIDGE", False)
    l04 = {"documentId": "l04", "title": "Student Regulations Handbook", "status": "approved", "chunkId": 4,
           "text": "Program: Applied Cybersecurity | Credit hours: 60 | Fee per hour (JOD): 24"}
    first_answer = "لا توجد وثيقة معتمدة تذكر عدد الساعات [1]."
    r, _ = two_eyes(monkeypatch, lambda q: [D87, l04] if "credit" in q else [D87], lambda q: [],
                    [first_answer, "كم ساعة | how many credit hours", "60 ساعة معتمدة [2]."])
    assert "60" in r.answer and [c.documentId for c in r.citations] == ["l04"]
    # the second look cites only what the first answer cited: the first answer stands
    r, _ = two_eyes(monkeypatch, lambda q: [D87], lambda q: [],
                    [first_answer, "كم ساعة | how many credit hours", "الخطة تذكر 4 ساعات [1]."])
    assert r.answer.startswith("لا توجد وثيقة معتمدة")


def test_the_source_card_shows_the_sentence_closest_to_the_question():
    cover = {"documentId": "l04", "title": "Student Regulations Handbook", "status": "approved",
             "text": "[Student Regulations Handbook | StudentAffairs | approved | v1 | 2026-08-20]\n"
                     "Article 36: Late registration ends one week after classes begin.\n"
                     "Program: Mechatronics | Credit hours: 78 | Fee per hour (JOD): 21"}
    assert agent._snippet(cover, "What is the fee per hour for Mechatronics?").startswith("Program: Mechatronics")
    assert not agent._snippet(cover, "").startswith("[")          # never the metadata line


def test_a_sentence_denying_a_real_conflict_is_taken_out():
    text = "Set to 12 months [2], but a later letter says 6 months [1]. These sources do not contradict on the core terms."
    assert agent._drop_no_conflict(text) == "Set to 12 months [2], but a later letter says 6 months [1]."


Q3 = {"documentId": "q3", "title": "تقرير المشتريات للربع الثالث 2026", "status": "approved",
      "text": "بلغ إجمالي المشتريات في الربع الثالث 412,500 دينار أردني عبر 63 أمر شراء."}
AUDIT = {"documentId": "d41", "title": "تقرير التدقيق الداخلي 2026", "status": "approved",
         "text": "نتيجة التدقيق على المشتريات: ضعف في توثيق عروض الأسعار لـ 4 أوامر شراء."}


def test_another_report_is_never_presented_as_the_audit(monkeypatch):
    # the audit report is not among the results (the user may not open it): the procurement report is not the audit
    q = "اشرح شو نتيجة التدقيق عالمشتريات"
    uniform = ask(monkeypatch, "بدي اعرف قديش راتب مدير المشتريات", []).answer
    r = ask(monkeypatch, q, [Q3], llm_answer="نتيجة التدقيق هي إجمالي مشتريات قدره 412,500 دينار [1]")
    assert r.answer == uniform and r.flags == ["no_evidence"] and r.citations == []


def test_the_audit_report_itself_still_answers(monkeypatch):
    r = ask(monkeypatch, "اشرح شو نتيجة التدقيق عالمشتريات", [AUDIT],
            llm_answer="نتيجة التدقيق: ضعف في توثيق عروض الأسعار لـ 4 أوامر شراء [1]")
    assert "4" in r.answer and [c.documentId for c in r.citations] == ["d41"]
