# ai-service/tests/test_boilerplate.py
"""From the ai-service folder: python -m pytest tests/test_boilerplate.py"""
from ingest import boilerplate

HEADER = "المؤسسة التجريبية للتدريب التقني"
NOTICE = "بيانات اختبار مصطنعة: لا تمثل أي جهة أو شخص حقيقي"


def chunk(i, body, marker=True):
    first = f"[وثيقة {i} | HR | approved | v1 | 2026-01-01]\n" if marker else ""
    return f"{first}{HEADER}\n{NOTICE}\n{body}"


def corpus(n=30, holders=30):
    """n documents; the first `holders` of them carry the two boilerplate lines."""
    return [[chunk(i, f"نص خاص بالوثيقة رقم {i} عن موضوع مختلف") if i < holders
             else f"[وثيقة {i} | HR | approved | v1 | 2026-01-01]\nنص خاص بالوثيقة رقم {i}"] for i in range(n)]


def test_lines_on_many_documents_are_found_and_content_is_not():
    found = boilerplate.find(corpus())
    assert found == {boilerplate.line_key(HEADER), boilerplate.line_key(NOTICE)}


def test_the_marker_lines_are_never_boilerplate():
    docs = [[f"[same title | HR | approved | v1 | 2026-01-01]\n§ المادة 1\nنص رقم {i} مختلف تماما"]
            for i in range(30)]
    assert boilerplate.find(docs) == set()


def test_a_small_corpus_or_a_rare_line_is_left_alone():
    assert boilerplate.find(corpus(n=10, holders=10)) == set()          # too few documents to tell
    assert boilerplate.find(corpus(n=100, holders=4)) == set()           # 4 documents: content
    assert boilerplate.find(corpus(n=100, holders=12)) != set()          # 12 % of the documents


def test_the_line_is_the_same_with_other_marks_spaces_and_colon_places():
    one = boilerplate.line_key("بيانات اختبار مصطنعة :لا تمثل أي جهة")
    two = boilerplate.line_key("بَيانات  اختبار مصطنعة: لا تمثل أي جهة")
    assert one == two


def test_two_word_lines_are_never_counted():
    docs = [[f"[d{i} | a | b | c | d]\nالموارد البشرية\nنص مختلف {i} هنا"] for i in range(40)]
    assert boilerplate.find(docs) == set()


def test_the_embedded_text_loses_the_boilerplate_but_keeps_the_markers():
    found = boilerplate.find(corpus())
    text = chunk(1, "المادة 5: يسجل الحضور بنظام البصمة")
    cut = boilerplate.for_embedding(text, found)
    assert HEADER not in cut and NOTICE not in cut
    assert cut == "[وثيقة 1 | HR | approved | v1 | 2026-01-01]\nالمادة 5: يسجل الحضور بنظام البصمة"
    assert HEADER in text                                  # the text itself is not changed
    assert boilerplate.for_embedding(text, set()) == text


def test_a_chunk_that_is_only_boilerplate_is_not_embedded_empty():
    found = boilerplate.find(corpus())
    only = f"[وثيقة 1 | HR | approved | v1 | 2026-01-01]\n{HEADER}\n{NOTICE}"
    assert boilerplate.for_embedding(only, found) == only
