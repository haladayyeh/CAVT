from app.levels import best_sentences, choose_level, detect_conflict

D01 = {"documentId": "d01", "title": "إجراء المشتريات (إصدار 3)", "status": "approved",
       "text": "الحالة: معتمد. الصلاحيات المالية: يحق لرئيس القسم الموافقة على مشتريات حتى 3,000 دينار أردني. "
               "عدد العروض: عرض واحد يكفي حتى 500 دينار."}
D38 = {"documentId": "d38", "title": "مصفوفة الصلاحيات المالية", "status": "approved",
       "text": "الموافقة على المشتريات: رئيس القسم حتى 5,000 دينار أردني، المدير المالي من 5,001 إلى 25,000 دينار."}
D02 = {**D01, "documentId": "d02", "status": "superseded",
       "text": "الصلاحيات المالية: يحق لرئيس القسم الموافقة على مشتريات حتى 2,000 دينار أردني."}
D10 = {"documentId": "d10", "title": "محضر اجتماع مع الشريك X", "status": "approved",
       "text": "القرار الأول: مدة الاتفاقية 12 شهراً تبدأ من 2026-04-01 وتنتهي في 2027-03-31."}
D11 = {"documentId": "d11", "title": "Partner X follow-up letter", "status": "approved",
       "text": "We confirm that our cooperation agreement with Partner X runs for 6 months ending 2026-09-30."}

Q = "قديش بقدر رئيس القسم يوافق عالمشتريات لحالو؟"


def test_level1_exact_sentence_from_dialect_question():
    best = best_sentences(Q, [D01], k=1)[0]
    assert "3,000" in best["sentence"]
    assert choose_level(Q, [D01], llm_available=False) == (1, "clear_sentence")


def test_conflict_between_two_approved_docs():
    assert detect_conflict(Q, [D01, D38]) is not None


def test_superseded_version_is_not_a_conflict():
    assert detect_conflict(Q, [D01, D02]) is None


def test_explain_question_goes_to_llm_only_when_available():
    q = "شو اتفقنا مع الشريك X؟"
    assert choose_level(q, [D10, D11], llm_available=True)[0] == 2
    assert choose_level(q, [D10, D11], llm_available=False)[0] in (0, 1)   # no LLM: sentence or documents list


def test_followups_and_documents_need_no_llm():
    assert choose_level("في كتب لسا ما انرد عليها؟", [], llm_available=True) == (0, "followups")
    assert choose_level("بدي الكتاب الي بحكي عن تاخير الاجهزه", [D01], llm_available=True) == (0, "documents")


# ---- relevance gate + boilerplate (measured on the CAVT dummy set) ----
HEADER = "المؤسسة التجريبية للتدريب التقني\nبيانات اختبار مصطنعة: لا تمثل أي جهة أو شخص حقيقي\n"
D05_LIKE = {"documentId": "d127", "title": "تعميم تشكيل لجنة التحول الرقمي", "status": "approved",
            "text": HEADER + "تُشكَّل لجنة التحول الرقمي برئاسة مدير تقنية المعلومات."}
D30 = {"documentId": "d30", "title": "سياسة الدوام والحضور", "status": "approved",
       "text": HEADER + "يُسمح بتأخير صباحي لا يتجاوز 15 دقيقة، ثلاث مرات في الشهر."}


def test_unrelated_results_give_no_evidence():
    # a staff member asks about a salary he may not see: what he CAN see is not about it
    assert choose_level("بدي اعرف قديش راتب مدير المشتريات", [D30], llm_available=True) == (0, "no_evidence")
    assert choose_level("بدي اعرف قديش راتب مدير المشتريات", [D30], llm_available=False) == (0, "no_evidence")


def test_letterhead_is_never_the_answer():
    best = best_sentences("المؤسسة التجريبية للتدريب", [D05_LIKE, D30], k=3)
    assert all("المؤسسة التجريبية" not in b["sentence"] for b in best)


def test_weak_match_without_llm_lists_documents():
    q = "صباحي مرات والإجازات والمغادرات والرواتب"   # 2 of 5 words in one sentence: related, not answered
    assert choose_level(q, [D30], llm_available=False) == (0, "weak_match")
    assert choose_level(q, [D30], llm_available=True) == (2, "weak_match")


def test_same_meaning_other_words_passes_the_gate():
    q = "lab equipment tender winner"                           # English question, Arabic document
    hit = {"documentId": "d108", "status": "approved", "text": "كتاب ترسية عطاء الأجهزة المخبرية على شركة الميزان."}
    assert choose_level(q, [hit], llm_available=False) == (0, "no_evidence")                      # words only
    assert choose_level(q, [hit], llm_available=False, similarity=lambda: 0.40) == (0, "semantic_match")
    assert choose_level(q, [hit], llm_available=True, similarity=lambda: 0.53) == (2, "semantic_match")
    assert choose_level(q, [hit], llm_available=True, similarity=lambda: 0.30) == (0, "no_evidence")


def test_similarity_is_not_computed_when_words_are_enough():
    def boom():
        raise AssertionError("embedding should not run")
    assert choose_level(Q, [D01], llm_available=False, similarity=boom) == (1, "clear_sentence")
