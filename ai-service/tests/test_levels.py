import pytest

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


# ---- quantities, and a conflict that a source itself reports ----
from app.levels import detect_reported_conflict, quantities, split_sentences  # noqa: E402

AR_12 = "القرار الأول: مدة الاتفاقية 12 شهرا تبدأ من 2026-04-01 وتنتهي في 2027-03-31."
EN_6 = "We confirm that our cooperation runs\nfor 6 months ending 2026-09-30, covering 40 trainees."
REPORT = ("[طلب توضيح مدة الاتفاقية | Programs | approved | v1 | 2026-06-02]\n"
          "نشير إلى كتابكم الذي تضمن أن مدة التعاون 6 أشهر، بينما نص محضر الاجتماع\n"
          "المؤرخ 2026-03-22 على مدة 12 شهرا. نرجو التكرم بتوضيح المدة المعتمدة.")


def hit(doc, text, status="approved"):
    return {"documentId": doc, "text": text, "status": status, "title": doc}


def test_quantities_arabic_english_and_money_first():
    assert quantities(AR_12) == {"month": {"12"}}
    assert quantities(EN_6) == {"month": {"6"}, "trainee": {"40"}}
    assert quantities("equipment valued at JOD 15,000 and 15,000 دينار أردني") == {"money": {"15000"}}
    assert quantities("التاريخ 2026-03-22 والرقم MIN/2026/0015") == {}


def test_reported_conflict_across_lines_with_the_other_side():
    hits = [hit("D10", AR_12), hit("D89", REPORT), hit("D11", EN_6)]
    assert detect_reported_conflict(hits) == [1, 0]


def test_no_reported_conflict_without_a_discrepancy_or_for_shares():
    # two different values on both sides of "بينما", but nothing says they disagree: two facts, not a conflict
    plain = "يحق لرئيس القسم الموافقة حتى 3,000 دينار، بينما يوافق المدير المالي حتى 20,000 دينار."
    assert detect_reported_conflict([hit("D1", plain)]) is None
    # percentages of a breakdown are not a duration or an amount
    shares = "نرجو التوضيح: الرواتب 58%، بينما التدريب 22%."
    assert detect_reported_conflict([hit("D2", shares)]) is None
    # an old version or a draft never raises a conflict
    assert detect_reported_conflict([hit("D89", REPORT, "superseded")]) is None


def test_chunk_header_is_never_a_sentence():
    text = "[سياسة كلمات المرور | IT | approved | v2 | 2026-05-01]\nيجب أن تتكون كلمة المرور من 12 حرفا على الأقل."
    assert split_sentences(text) == ["يجب أن تتكون كلمة المرور من 12 حرفا على الأقل."]
    glued = "[Backup Plan | IT | approved | v1 | 2026-01-01] Daily backups are kept for 30 days."
    assert split_sentences(glued) == ["Daily backups are kept for 30 days."]


def test_wanted_language():
    from app.levels import wanted_language
    assert wanted_language("بدي دليل الموظف بالانجليزي") == "en"
    assert wanted_language("Employee handbook in English") == "en"
    assert wanted_language("بدي سياسة الجودة بالعربي") == "ar"
    assert wanted_language("بدي دليل الموظف") is None


def test_subject_line_is_never_quoted():
    from app.levels import candidate_sentences
    h = {"text": "الموضوع: طلب توضيح مدة الاتفاقية\nنرجو التكرم بتوضيح المدة المعتمدة خطيا في موعد أقصاه 2026-06-20."}
    assert candidate_sentences(h, set()) == ["نرجو التكرم بتوضيح المدة المعتمدة خطيا في موعد أقصاه 2026-06-20."]


def test_diversify_one_document_cannot_fill_every_place():
    from app.levels import diversify
    manual = [{"documentId": "manual", "n": i} for i in range(5)]
    plan = {"documentId": "plan", "n": 0}
    hits = manual[:3] + [plan] + manual[3:]
    out = diversify(hits, k=4, per_document=2)
    assert [h["documentId"] for h in out] == ["manual", "manual", "plan", "manual"]


def test_diversify_is_soft_when_one_document_is_all_there_is():
    from app.levels import diversify
    manual = [{"documentId": "manual", "n": i} for i in range(5)]
    assert [h["n"] for h in diversify(manual, k=4, per_document=2)] == [0, 1, 2, 3]


def test_the_section_line_is_never_quoted():
    text = "[اللائحة | HR | approved | 1 | 2025]\n§ المادة 73: الإجازات السنوية والرصيد المرحل للموظف\nيجوز ترحيل رصيد الإجازة على ألا يتجاوز عشرة أيام."
    sentences = split_sentences(text)
    assert sentences == ["يجوز ترحيل رصيد الإجازة على ألا يتجاوز عشرة أيام."]


def test_the_keyword_search_gets_the_topic_words_only():
    from app.levels import keywords
    assert keywords("How many absences is a student allowed?") == "absences student allowed"
    assert "الغياب" in keywords("قديش مسموحلي اغيب؟").split()          # dialect word looked up without the "؟"
    assert "قديش" not in keywords("قديش مسموحلي اغيب؟").split()
    assert keywords("شو هاد؟").startswith("شو هاد")                     # nothing left: the whole question


def test_a_sentence_wrapped_by_the_pdf_is_joined_back():
    text = ("Article 70: Students arriving late to an exam are not allowed inside the exam hall, unless a\n"
            "specific decision states otherwise.\n"
            "Article 71: Mobile phones are not allowed.")
    assert split_sentences(text)[0].endswith("unless a specific decision states otherwise.")
    assert split_sentences(text)[1].startswith("Article 71")


def test_lists_titles_and_table_rows_are_not_joined():
    assert len(split_sentences("الوثائق المطلوبة للتقديم على المنحة\n1. صورة عن الهوية الشخصية للطالب\n"
                               "2. كشف علامات الفصل الأخير")) == 3
    rows = "الاسم: شركة الميزان للتجهيزات | المبلغ: 87,400 دينار\nالاسم: شركة الرؤية للتوريدات | المبلغ: 83,900 دينار"
    assert len(split_sentences(rows)) == 2


def test_a_whole_letter_with_no_full_stop_is_never_quoted():
    # a circular with no full stops came out as one 70-word "sentence" and was quoted for an attendance question
    from app.levels import best_sentences
    blob = " ".join(["تعميم ساعات الدوام الصيفي إلى جميع الموظفين من مسؤول الديوان التاريخ الرقم الموضوع"] * 6)
    policy = "يسمح بتأخير صباحي لا يتجاوز 15 دقيقة عن الدوام ثلاث مرات في الشهر."
    best = best_sentences("ازا تاخرت عالدوام شو بصير؟", [{"text": blob, "documentId": "c"},
                                                          {"text": policy, "documentId": "p"}], k=1)
    assert best and best[0]["sentence"] == policy


def test_a_letters_fields_and_letterhead_are_not_joined_into_one_sentence():
    memo = ("بيانات اختبار مصطنعة: لا تمثل أي جهة أو شخص حقيقي\n"
            "إلى: جميع الموظفين في المركز الرئيسي ومركز الأطراف\n"
            "الموضوع: تعميم ساعات الدوام الصيفي لعام 2026 لجميع الأقسام\n"
            "تعتمد ساعات الدوام الصيفي من الساعة 7:30 صباحا إلى 2:30 مساء من الأحد إلى الخميس.")
    sentences = split_sentences(memo)
    assert sentences[-1].startswith("تعتمد ساعات الدوام الصيفي")          # the real sentence stands alone
    assert not any("بيانات اختبار مصطنعة" in s and "تعتمد" in s for s in sentences)


def test_dialect_and_msa_words_meet_through_their_stems():
    from app.levels import _match
    from app.normalize import normalize as n
    assert _match(n("تاخرت"), n("بتأخير")) and _match(n("عالدوام"), n("الدوام"))
    assert _match(n("مسموحلي"), n("مسموح")) and _match(n("الموظف"), n("الموظفين"))
    assert not _match(n("الدوام"), n("الدولة"))


def test_amounts_that_disagree_between_documents_are_not_quoted():
    from app.levels import numbers_disagree
    policy = {"documentId": "p", "status": "approved", "text": "مدة الإجازة السنوية للموظف 21 يوم عمل في السنة."}
    manual = {"documentId": "m", "status": "approved", "text": "يستحق الموظف إجازة سنوية لمدة 14 يوما بتقرير طبي."}
    assert numbers_disagree("كم يوم اجازه سنويه الي؟", [manual, policy])
    assert not numbers_disagree("كم يوم اجازه سنويه الي؟", [policy, {**policy, "documentId": "q"}])   # same number
    assert not numbers_disagree("شو سياسة الإجازة السنوية؟", [manual, policy])                    # not an amount


def test_filing_questions_are_told_apart_from_finding_a_document():
    from app.levels import is_filing_question
    assert is_filing_question("وين لازم احط تقرير التدريب الجديد؟")
    assert is_filing_question("Where should this training report be filed?")
    assert not is_filing_question("وين دليل الموظف؟")


def test_the_document_title_on_its_cover_is_never_quoted():
    from app.levels import candidate_sentences
    cover = {"documentId": "d30", "title": "سياسة الدوام والحضور", "status": "approved",
             "text": "[سياسة الدوام والحضور | HR | approved | v2 | 2026-02-01]\nسياسة الدوام والحضور\n"
                     "رقم الوثيقة: HR-D30 | الإصدار: 2"}
    rule = {"documentId": "d30", "title": "سياسة الدوام والحضور", "status": "approved",
            "text": "يسمح بالتأخير عن الدوام حتى 15 دقيقة، وبعدها يخصم التأخير من رصيد الإجازات."}
    best = best_sentences("شو بصير إذا تأخرت عن الدوام حسب سياسة الدوام والحضور؟", [cover, rule], k=1)
    assert "15 دقيقة" in best[0]["sentence"]
    assert all("رقم الوثيقة" in s for s in candidate_sentences(cover, set()))   # only the title line is dropped


def test_two_articles_of_one_document_with_different_amounts_go_to_the_llm():
    from app.levels import numbers_disagree
    a73 = {"documentId": "l01", "title": "اللائحة", "status": "approved",
           "text": "المادة 73: مدة الإجازة السنوية 21 يوم عمل، وترتفع إلى 30 يوما بعد 10 سنوات خدمة."}
    a82 = {"documentId": "l01", "title": "اللائحة", "status": "approved",
           "text": "المادة 82: يستحق الموظف إجازة سنوية لمدة 14 يوما في السنة بتقرير طبي معتمد."}
    assert numbers_disagree("كم يوم إجازة سنوية بستحق؟", [a82, a73])
    same = {**a73, "text": "المادة 90: مدة الإجازة السنوية 21 يوم عمل."}   # only the article number differs
    assert not numbers_disagree("كم يوم إجازة سنوية بستحق؟", [a73, same])


def test_a_quote_must_name_the_thing_counted():
    from app.levels import unit_missing
    letter = "نتقدم بطلب الموافقة على استحداث برنامج الأمن السيبراني التطبيقي بسعة 30 متدربا."
    assert unit_missing("كم ساعة معتمدة ببرنامج الأمن السيبراني التطبيقي؟", letter)
    assert not unit_missing("كم ساعة معتمدة؟", "عدد الساعات: 60")
    assert not unit_missing("كم يوم اجازه سنويه الي؟", "مدة الإجازة السنوية 21 يوم عمل.")
    assert not unit_missing("How many credit hours is it?", "Credit hours: 60")
    assert not unit_missing("قديش بقدر رئيس القسم يوافق؟", "حتى 3,000 دينار")     # no unit asked


@pytest.mark.parametrize("question", [
    "كم رسوم ساعة الميكاترونكس ؟",
    "قديش رسوم الساعة ببرنامج الميكاترونكس؟",
    "قديش سعر ساعة الميكاترونكس",
    "كم ساعة معتمدة ببرنامج الأمن السيبراني التطبيقي؟",
    "What is the fee per hour for Mechatronics?",
    "شو الخطة ازا وقعت السيرفرات كلها؟",
    "قديش مسموحلي أغيب؟",
    "إيمتا بتسكر المكتبة يوم الخميس؟",
    "وكم رسوم ساعة الأتمتة الصناعية؟",
    "طيب قديش الإجازة السنوية؟",
    "What time does the library close on Thursdays?",
    "مين فاز بعطاء الأجهزة المخبرية؟",
    "How many credit hours is Applied Cybersecurity?",
    "What are the conditions for a scholarship?",
])
def test_a_complete_question_stands_alone(question):
    from app import levels
    assert levels.stands_alone(question)


@pytest.mark.parametrize("question", [
    "وكم مدته؟",
    "كم رسومه بالساعة؟",
    "وكم سعر الساعة؟",
    "قديش رسومها؟",
    "وللموظفين؟",
    "How much is it?",
    "what about the duration?",
    "وشو شروطه؟",
    "شو مدة هاد البرنامج؟",
    "اشرحلي أكتر",
    "وكم مدتها وسعرها؟",
    "شو المصدر؟",
    "And the fee per hour?",
    "ترجمها للعربي",
    "ليش؟",
    "وكم عدد ساعاته؟",
    "Does it apply to employees?",
    "عطيني تفاصيل أكتر عنه",
])
def test_a_follow_up_does_not_stand_alone(question):
    from app import levels
    assert not levels.stands_alone(question)


def test_a_letterhead_line_is_never_the_answer():
    letter = {"documentId": "d11", "title": "Partner X follow-up letter", "status": "approved",
              "text": "Ref: IN/2026/0020 | Date: 2026-05-10\nSender: Partner X | Type: Incoming letter\n"
                      "Dear colleagues, further to our agreement, we confirm that our cooperation with Partner X runs "
                      "for 6 months ending 2026-09-30, covering the training of 40 trainees."}
    best = best_sentences("What was agreed with Partner X?", [letter], k=1)
    assert "6 months" in best[0]["sentence"]
    from app.levels import candidate_sentences
    assert any("Sender" in s for s in candidate_sentences(letter, set()))   # the LLM still reads it


def test_an_answer_with_two_durations_from_two_documents_is_a_conflict():
    from app.levels import answer_shows_conflict
    minutes = {"documentId": "d10", "status": "approved", "text": "القرار 1: مدة الاتفاقية 12 شهرا تبدأ من 2026-04-01."}
    letter = {"documentId": "d11", "status": "approved", "text": "our cooperation runs for 6 months ending 2026-09-30."}
    answer = ("The cooperation was set to 12 months starting April 1, 2026 [2], but a later letter says it runs for "
              "6 months [1]. These sources do not contradict on the core terms.")
    assert answer_shows_conflict(answer, [letter, minutes])
    assert not answer_shows_conflict("The cooperation runs for 12 months [1].", [letter, minutes])
    assert not answer_shows_conflict(answer, [letter])                       # one document: no conflict between two


def test_a_question_for_an_audit_needs_an_audit_among_the_sources():
    from app import levels
    q = "شو نتيجة التدقيق عالمشتريات؟"
    assert levels.kind_not_in_sources(q, ["تقرير المشتريات للربع الثالث 2026\nإجمالي المشتريات 412,500 دينار"]) == "audit"
    assert levels.kind_not_in_sources(q, ["تقرير التدقيق الداخلي 2026\nملاحظات التدقيق"]) is None
    assert levels.kind_not_in_sources("What did the audit find?", ["Internal Audit Report 2026"]) is None


def test_a_question_that_names_no_kind_is_never_stopped():
    from app import levels
    for q in ("قديش بقدر رئيس القسم يوافق عالمشتريات لحالو؟", "سلفه عالراتب قديش بقدر اخد؟", "شو اتفقنا مع الشريك اكس؟"):
        assert levels.kind_not_in_sources(q, ["سياسة السلف والعهد"]) is None
