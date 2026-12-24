"""The hint shown to the local LLM when a question names a program (glossary.json)."""
import asyncio

import pytest

from app import dialect, llm


@pytest.mark.parametrize("question, english", [
    ("كم رسوم ساعة الميكاترونكس؟", "Mechatronics"),
    ("قديش سعر الساعة بالميكاترونكس", "Mechatronics"),
    ("رسوم الاتمته الصناعيه", "Industrial Automation"),
    ("كم ساعة معتمدة ببرنامج الأمن السيبراني التطبيقي؟", "Cybersecurity"),
])
def test_a_program_name_brings_its_english_name(question, english):
    assert english in dialect.hints(question) and "never a watch" in dialect.hints(question)


@pytest.mark.parametrize("question, line, not_there", [
    ("إيمتا بتسكر المكتبة؟", "إيمتا = when, بتسكر = closes", "credit hour"),          # once "Is Imta Bet-Sker library closing?"
    ("كم مدة السحب والإضافة؟", "السحب والإضافة = add and drop period", "credit hour"),  # once "withdrawal and deposit"
    ("شو لازم ألبس بالمشغل؟", "المشغل = workshop", "credit hour"),                    # once "the gym"
    ("بدي منحه كيف بقدم؟", "= scholarship", "credit hour"),
    ("مين بلجنة العطاءات؟", "لجنة العطاءات = Tender Committee", "tenders"),          # the longer term only
])
def test_a_term_of_the_documents_is_translated_in_their_words(question, line, not_there):
    assert line in dialect.hints(question) and not_there not in dialect.hints(question)


@pytest.mark.parametrize("question, prompt_ends_with", [
    ("كم رسوم ساعة الميكاترونكس؟", "never a watch."),
    ("شو الخطة ازا وقعت السيرفرات كلها؟", "no explanation."),        # no program: the prompt measured before, unchanged
    ("شو سياسة أمن المعلومات؟", "no explanation."),
])
def test_only_a_question_about_a_program_changes_the_prompt(monkeypatch, question, prompt_ends_with):
    seen = []

    async def fake(system, messages):
        seen.append(system)
        return "x | y"
    monkeypatch.setattr(llm, "available", lambda: True)
    monkeypatch.setattr(llm, "complete", fake)
    asyncio.run(dialect.rewrite(question))
    assert seen[0].lower().endswith(prompt_ends_with)
