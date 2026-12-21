# ai-service/tests/test_chunk.py
"""From the ai-service folder: python -m pytest tests/test_chunk.py"""
import pytest

from ingest.chunk import chunk_pages, header, is_heading, words


def page(text, number=1, conf=None):
    return {"page": number, "text": text, "ocr_conf": conf}


def sentences(count, size=20, tag="s"):
    """`count` different sentences of `size` words each."""
    return " ".join(" ".join([f"{tag}{i}"] * (size - 1)) + " end." for i in range(count))


def test_chunks_are_150_to_250_words_and_the_last_sentence_is_repeated():
    chunks = chunk_pages([page(sentences(40))], "a.docx")
    assert len(chunks) > 2
    assert all(150 <= words(c["text"]) <= 250 for c in chunks[:-1])
    for before, after in zip(chunks, chunks[1:]):
        last = before["text"].rsplit("end. ", 1)[-1]
        assert after["text"].startswith(last)


def test_a_chunk_never_crosses_a_page():
    chunks = chunk_pages([page("الصفحة الأولى.", 1), page("الصفحة الثانية.", 2, 88.0)], "a.pdf")
    assert [(c["page"], c["text"], c["ocr_conf"], c["chunk_index"]) for c in chunks] == [
        (1, "الصفحة الأولى.", None, 0), (2, "الصفحة الثانية.", 88.0, 1)]


def test_numbers_are_not_cut():
    text = "القيمة 3,000 دينار. " * 100 + "النسبة 2.5 بالمئة."
    chunks = chunk_pages([page(text)], "a.docx")
    joined = " ".join(c["text"] for c in chunks)
    assert "3,000 دينار" in joined and "2.5 بالمئة" in joined


def test_headings_start_a_new_chunk_and_are_recorded():
    text = ("الفصل الأول\nتمهيد قصير.\nالمادة 2: الإجازات\nيستحق الموظف إجازة سنوية.\n"
            "Section 3 Travel\nTravel needs approval.")
    chunks = chunk_pages([page(text)], "a.docx")
    assert [c["section"] for c in chunks] == ["الفصل الأول", "المادة 2: الإجازات", "Section 3 Travel"]
    assert chunks[1]["text"] == "المادة 2: الإجازات\nيستحق الموظف إجازة سنوية."


def test_a_heading_followed_by_a_heading_stays_together():
    chunks = chunk_pages([page("الفصل الأول\nالمادة 1: التعريفات\nنص المادة.")], "a.docx")
    assert len(chunks) == 1 and chunks[0]["section"] == "المادة 1: التعريفات"


def test_the_section_continues_on_the_next_page():
    chunks = chunk_pages([page("المادة 4: الدوام\nنص."), page("تكملة.", 2)], "a.pdf")
    assert [c["section"] for c in chunks] == ["المادة 4: الدوام"] * 2


@pytest.mark.parametrize("line, expected", [
    ("المادة (5)", True), ("الفصل الثاني: المشتريات", True), ("Article 7", True),
    ("المادة المستخدمة في المختبر خطرة.", False), ("المادية لا تكفي", False),
    ("يعمل الموظف حسب المادة 5", False)])
def test_heading_detection(line, expected):
    assert is_heading(line) is expected


def test_table_rows_are_never_cut():
    rows = [f"البند: بند {i} | المبلغ: {i},000 | الملاحظة: معتمد" for i in range(1, 80)]
    chunks = chunk_pages([page("\n".join(rows))], "budget.docx")
    kept = [line for c in chunks for line in c["text"].split("\n")]
    assert set(rows) <= set(kept) and len(chunks) > 1
    assert all(words(c["text"]) <= 300 for c in chunks)


def test_header_is_on_every_chunk_and_counts_towards_300_words():
    meta = {"title": "إجراء المشتريات", "department": "المالية", "status": "approved",
            "version": "2.0"}
    head = "[إجراء المشتريات | المالية | approved | 2.0 | -]"
    chunks = chunk_pages([page(sentences(60))], "a.docx", meta=meta)
    assert header(meta) == head
    assert all(c["text"].startswith(head + "\n") and words(c["text"]) <= 300 for c in chunks)
    assert header({}) == "" and header(None) == ""


def test_one_very_long_sentence_is_cut_between_words():
    chunks = chunk_pages([page(" ".join(f"w{i}" for i in range(900)))], "a.docx")
    assert all(words(c["text"]) <= 300 for c in chunks)
    assert {w for c in chunks for w in c["text"].split()} == {f"w{i}" for i in range(900)}


def test_empty_pages_give_no_chunks():
    assert chunk_pages([page("  \n ")], "a.docx") == []


def test_no_machine_folder_is_stored(tmp_path):
    assert chunk_pages([page("نص.")], tmp_path / "file.docx")[0]["source"] == "file.docx"


def test_answer_key_is_refused(tmp_path):
    with pytest.raises(ValueError):
        chunk_pages([page("x")], tmp_path / "_answer_key" / "a.txt")


@pytest.mark.parametrize("options", [{"hard_limit": 0}, {"max_words": 0},
                                     {"min_words": 300, "max_words": 100}])
def test_impossible_sizes(options):
    with pytest.raises(ValueError):
        chunk_pages([page("x")], "a.docx", **options)


def test_a_chunk_deep_in_a_section_carries_its_heading():
    # a long section: its later chunks do not start with the heading, so they carry "§ <heading>"
    sentence = "يجوز ترحيل رصيد الإجازة السنوية إلى السنة التالية ضمن الحدود المقررة في هذه اللائحة."
    text = "المادة 73: الإجازات السنوية\n" + " ".join([sentence] * 60)
    chunks = chunk_pages([{"page": 1, "text": text}], "DIWAN/a.docx", {"title": "اللائحة", "department": "HR"})
    assert len(chunks) > 1
    assert "§" not in chunks[0]["text"]                       # starts with the heading itself
    assert all("\n§ المادة 73: الإجازات السنوية\n" in c["text"] for c in chunks[1:])
    assert all(words(c["text"]) <= 300 for c in chunks)
