# ai-service/tests/test_extract.py
"""From the ai-service folder: python -m pytest tests/test_extract.py  (no dataset needed)"""
import io
import struct
import zipfile
import zlib

import pytest
from docx import Document
from docx.enum.text import WD_BREAK

from ingest import extract
from ingest.extract import check_manifest, extract_pages, has_broken_lam_alef

LONG_LINE = "هذا نص عربي طويل بما يكفي لتجاوز الحد"


def tiny_png():
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    header = struct.pack(">IIBBBBB", 8, 8, 8, 0, 0, 0, 0)
    pixels = zlib.compress((b"\x00" + b"\xff" * 8) * 8)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", pixels) + chunk(b"IEND", b"")


def make_pdf(path, pages, image_on=()):
    """Tiny valid PDF, one page per string (Latin only); image_on = pages that get a picture."""
    kids = " ".join(f"{5 + 2 * i} 0 R" for i in range(len(pages)))
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>".encode(),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Type /XObject /Subtype /Image /Width 1 /Height 1 /ColorSpace /DeviceGray "
        b"/BitsPerComponent 8 /Length 1 >>\nstream\n\x80\nendstream",
    ]
    for i, text in enumerate(pages):
        stream = f"BT /F1 12 Tf 50 700 Td ({text}) Tj ET"
        if i + 1 in image_on:
            stream += " q 100 0 0 100 50 400 cm /Im1 Do Q"
        objects.append("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources "
                       "<< /Font << /F1 3 0 R >> /XObject << /Im1 4 0 R >> >> "
                       f"/Contents {6 + 2 * i} 0 R >>".encode())
        objects.append(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream".encode())
    data, offsets = b"%PDF-1.4\n", []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(data))
        data += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = "".join(f"{o:010d} 00000 n \n" for o in offsets)
    data += (f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n{xref}"
             f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
             f"startxref\n{len(data)}\n%%EOF\n").encode()
    path.write_bytes(data)


def save_docx(path, *paragraphs):
    doc = Document()
    for text in paragraphs:
        doc.add_paragraph(text)
    doc.save(path)


def test_docx_order_table_and_page_breaks(tmp_path):
    doc = Document()
    doc.add_paragraph("إجراء المشتريات المعتمد")
    table = doc.add_table(rows=3, cols=2)
    for cell, value in zip(table._cells, ["الدور", "الحد", "رئيس القسم", "3,000"]):
        cell.text = value
    table.cell(2, 0).merge(table.cell(2, 1)).text = "ملاحظة عامة"
    doc.add_paragraph("نهاية الصفحة الأولى").add_run().add_break(WD_BREAK.PAGE)
    doc.add_paragraph("هذه هي الصفحة الثانية من الوثيقة")
    doc.add_paragraph("وهذه هي الصفحة الثالثة من الوثيقة").paragraph_format.page_break_before = True
    doc.add_section()
    doc.add_paragraph("وهذه هي الصفحة الرابعة من الوثيقة")
    doc.save(tmp_path / "a.docx")

    pages = extract_pages(tmp_path / "a.docx")
    assert [p["page"] for p in pages] == [1, 2, 3, 4]
    assert pages[0]["text"].split("\n") == [
        "إجراء المشتريات المعتمد", "الدور: رئيس القسم | الحد: 3,000",
        "الدور: ملاحظة عامة", "نهاية الصفحة الأولى"]
    assert set(pages[0]) == {"page", "text", "ocr_conf", "needs_ocr", "has_images"}
    assert not any(p["needs_ocr"] or p["has_images"] for p in pages)


@pytest.mark.parametrize("text, picture, needs_ocr", [
    ("ملحق", False, False),  # short .docx without pictures: nothing to OCR
    ("", False, False),
    ("ملحق", True, True),
    (LONG_LINE, True, False),
])
def test_short_docx_ocr_rule(tmp_path, text, picture, needs_ocr):
    doc = Document()
    doc.add_paragraph(text)
    if picture:
        doc.add_picture(io.BytesIO(tiny_png()))
    doc.save(tmp_path / "a.docx")
    page = extract_pages(tmp_path / "a.docx")[0]
    assert (page["has_images"], page["needs_ocr"]) == (picture, needs_ocr)
    assert page["text"] == text


def test_docx_pictures_are_found_per_page_and_inside_tables(tmp_path):
    doc = Document()
    doc.add_paragraph(LONG_LINE).add_run().add_break(WD_BREAK.PAGE)
    cell = doc.add_table(rows=2, cols=1).cell(1, 0)
    cell.paragraphs[0].add_run().add_picture(io.BytesIO(tiny_png()))
    doc.save(tmp_path / "a.docx")

    pages = extract_pages(tmp_path / "a.docx")
    assert [p["has_images"] for p in pages] == [False, True]
    assert "\ue000" not in "".join(p["text"] for p in pages)
    assert list(extract.docx_page_images(tmp_path / "a.docx")) == [2]


def test_pdf_pages_blank_page_and_pictures(tmp_path):
    make_pdf(tmp_path / "a.pdf", ["This page has enough text to be kept.", "", ""], image_on={2})
    pages = extract_pages(tmp_path / "a.pdf")
    assert [p["needs_ocr"] for p in pages] == [False, True, True]
    assert [p["has_images"] for p in pages] == [False, True, False]
    assert "enough text" in pages[0]["text"]


def test_pdf_text_is_nfkc_normalised_and_cleaned(tmp_path, monkeypatch):
    (tmp_path / "a.pdf").write_bytes(b"%PDF-1.4")
    raw = "\u202b\uFEFB \uFEF3\uFECC\uFE98\uFEE4\uFEAA \uFF11\uFF12\u202c   \nالسطر الثاني من الصفحة\f"
    monkeypatch.setattr(extract, "_run_tool", lambda cmd: raw if cmd[0] == "pdftotext" else "")
    pages = extract_pages(tmp_path / "a.pdf")
    assert len(pages) == 1
    assert pages[0]["text"] == "لا يعتمد 12\nالسطر الثاني من الصفحة"


# pytest names tmp_path after the test and its ids, so "answer_key" must not be in them
@pytest.mark.parametrize("folder", ["answer_key", "_answer_key", "_Answer_Key"],
                         ids=["plain", "underscore", "capitals"])
def test_secret_folder_is_blocked(tmp_path, folder):
    save_docx(tmp_path / "ordinary.docx", LONG_LINE)
    extract_pages(tmp_path / "ordinary.docx")  # the guard does not block everything
    secret = tmp_path / "CAVT_Dummy_Dataset" / folder / "a.docx"
    secret.parent.mkdir(parents=True)
    Document().save(secret)
    link = tmp_path / "innocent.docx"
    link.symlink_to(secret)
    dotted = tmp_path / "CAVT_Dummy_Dataset" / folder / ".." / folder / "a.docx"
    for path in (secret, link, dotted, secret.parent / "missing.pdf"):
        with pytest.raises(ValueError):
            extract_pages(path)
    with pytest.raises(ValueError):
        check_manifest(secret.parent / "manifest.csv")


def test_bad_files_fail_loudly(tmp_path):
    (tmp_path / "a.xyz").write_text("x", encoding="utf-8")
    with pytest.raises(ValueError):
        extract_pages(tmp_path / "a.xyz")
    for name in ("bad.docx", "bad.pdf"):
        (tmp_path / name).write_bytes(b"not a document")
        with pytest.raises(RuntimeError):
            extract_pages(tmp_path / name)
    with pytest.raises(FileNotFoundError):
        extract_pages(tmp_path / "none.pdf")


@pytest.mark.parametrize("damage", ["xml", "zip"])
def test_damaged_docx_is_reported_not_crashing(tmp_path, damage):
    save_docx(tmp_path / "good.docx", LONG_LINE)
    broken = tmp_path / "broken.docx"
    if damage == "xml":  # the document part is cut off
        with zipfile.ZipFile(tmp_path / "good.docx") as source, zipfile.ZipFile(broken, "w") as target:
            for item in source.infolist():
                data = source.read(item.filename)
                target.writestr(item, data[:200] if item.filename == "word/document.xml" else data)
    else:  # compressed bytes are overwritten
        raw = bytearray((tmp_path / "good.docx").read_bytes())
        start = raw.find(b"word/document.xml") + 40
        raw[start:start + 60] = bytes(60)
        broken.write_bytes(raw)
    with pytest.raises(RuntimeError, match="not a valid .docx"):
        extract_pages(broken)


def test_broken_lam_alef_is_detected():
    assert has_broken_lam_alef("ال يعتمد اإلجراء إال بعد المراجعة")
    assert not has_broken_lam_alef("لا يعتمد الإجراء إلا بعد المراجعة في الأقسام")


def test_manifest_prints_one_summary_line(tmp_path, capsys, monkeypatch):
    root = tmp_path / "data"
    (root / "DIWAN").mkdir(parents=True)
    (root / "_answer_key").mkdir()
    save_docx(root / "DIWAN" / "a.docx", LONG_LINE)
    make_pdf(root / "DIWAN" / "b.pdf", [""])
    (root / "manifest.csv").write_text(
        "id,path\n1,DIWAN/a.docx\n2,DIWAN\\b.pdf\n3,_answer_key/c.docx\n4,DIWAN/missing.pdf\n",
        encoding="utf-8-sig")
    opened = []
    real = extract.extract_pages
    monkeypatch.setattr(extract, "extract_pages", lambda p: opened.append(p.name) or real(p))

    assert check_manifest(root / "manifest.csv") == 1
    assert capsys.readouterr().out == (
        "rows: 3 | docx: 1 | pdf: 1 | need OCR: 1 | broken Arabic: 0 | failed: 1\n")
    assert opened == ["a.docx", "b.pdf"]  # the answer_key row was never opened


@pytest.mark.parametrize("content, message", [
    ("id,title\n1,x\n", "no .docx or .pdf path"),
    ("id,path\n1,gone.pdf\n", "none of the 1 .docx/.pdf files"),
])
def test_manifest_without_files_explains_why(tmp_path, capsys, content, message):
    (tmp_path / "manifest.csv").write_text(content, encoding="utf-8")
    assert check_manifest(tmp_path / "manifest.csv") == 2
    assert message in capsys.readouterr().out


def test_missing_manifest_does_not_crash(tmp_path, capsys):
    assert check_manifest(tmp_path / "manifest.csv") == 2
    assert "manifest not found" in capsys.readouterr().out


# --- Arabic text of a PDF: what pdftotext breaks and extract.repair_arabic puts right -----------

from collections import Counter  # noqa: E402


def page_words(*words):
    return Counter(extract._key(word) for word in words)


def test_a_word_cut_in_two_is_joined_when_the_page_has_the_whole_word():
    reference = page_words("يسَّجل", "يسَّجل", "الحضور")
    assert extract.repair_arabic("يسَّج ل الحضور", reference) == "يسَّجل الحضور"
    # cut in three pieces
    assert extract.repair_arabic("ي سج ل الحضور", page_words("يسجل", "يسجل")) == "يسجل الحضور"


def test_two_real_words_are_never_glued():
    reference = page_words("في", "في", "المؤسسة", "المؤسسة", "فيالمؤسسة")
    assert extract.repair_arabic("في المؤسسة", reference) == "في المؤسسة"
    # the joined form must be more frequent than each part, not just present
    assert extract.repair_arabic("في المؤسسة", page_words("فيالمؤسسة", "في", "في")) == "في المؤسسة"
    # no reference (PyMuPDF missing): nothing is joined
    assert extract.repair_arabic("يسَّج ل الحضور", None) == "يسَّج ل الحضور"


def test_the_damma_in_front_of_a_word_and_the_article_number_are_put_right():
    assert extract.repair_arabic("المادة ُ :55يسَّجل الحضور") == "المادة 55: يسَّجل الحضور"
    assert extract.repair_arabic("المادة  :164يحظر على الموظف") == "المادة 164: يحظر على الموظف"
    assert extract.repair_arabic("وُيرفع تقرير") == "وُيرفع تقرير"   # a mark inside a word stays


def test_a_colon_or_stop_in_front_of_the_next_word_goes_back_behind_its_own():
    assert extract.repair_arabic("الدوام :الرسمي") == "الدوام: الرسمي"
    assert extract.repair_arabic("السنوية .ولا يجوز") == "السنوية. ولا يجوز"
    # times, numbers and abbreviations are left alone
    for fine in ("من الساعة 8:00صباحًا", "ص.ب 123", "الدوام: الرسمي", "3.5 أيام"):
        assert extract.repair_arabic(fine) == fine


def test_the_repair_runs_on_every_pdf_page_and_survives_a_missing_pymupdf(tmp_path, monkeypatch):
    (tmp_path / "a.pdf").write_bytes(b"%PDF-1.4")
    raw = "المادة  :55يسَّج ل الحضور في الموعد\f"
    monkeypatch.setattr(extract, "_run_tool", lambda cmd: raw if cmd[0] == "pdftotext" else "")
    monkeypatch.setattr(extract, "_reference_words", lambda path: [page_words("يسَّجل", "يسَّجل")])
    assert extract_pages(tmp_path / "a.pdf")[0]["text"] == "المادة 55: يسَّجل الحضور في الموعد"
    monkeypatch.setattr(extract, "_reference_words", lambda path: [])   # PyMuPDF not there
    assert extract_pages(tmp_path / "a.pdf")[0]["text"] == "المادة 55: يسَّج ل الحضور في الموعد"


def test_a_cover_grid_of_names_and_values_is_read_row_by_row():
    from docx.table import Table
    doc = Document()
    grid = doc.add_table(rows=2, cols=4)
    for r, row in enumerate([["رقم الوثيقة", "IT-D87", "القسم", "تقنية المعلومات"],
                             ["الإصدار", "1", "التاريخ", "2026-12-03"]]):
        for c, value in enumerate(row):
            grid.cell(r, c).text = value
    assert extract._table_text(grid) == ("رقم الوثيقة: IT-D87 | القسم: تقنية المعلومات\n"
                                         "الإصدار: 1 | التاريخ: 2026-12-03")
    plain = doc.add_table(rows=2, cols=2)       # a real table keeps its first row as column names
    for r, row in enumerate([["الجهة", "التحويلة"], ["مشرف السلامة", "220"]]):
        for c, value in enumerate(row):
            plain.cell(r, c).text = value
    assert extract._table_text(plain) == "الجهة: مشرف السلامة | التحويلة: 220"


def test_a_pdf_table_keeps_each_number_with_its_row():
    from ingest.extract import pdf_tables
    page = ("               رسوم الدورات القصيرة 2027\n"
            "الحد الأقصى للمشاركين        الرسوم (دينار)          عدد الساعات                  الدورة\n"
            "                    20                       90                    16         السلامة المهنية الأساسية\n"
            "                    20                       70                    12                الإسعافات الأولية\n"
            "بيانات اختبار مصطنعة")
    text, header = pdf_tables(page)
    assert ("الدورة: السلامة المهنية الأساسية | عدد الساعات: 16 | الرسوم (دينار): 90 | "
            "الحد الأقصى للمشاركين: 20") in text
    assert "رسوم الدورات القصيرة 2027" in text and "بيانات اختبار مصطنعة" in text
    # the table goes on to the next page without its header row
    more, _ = pdf_tables("     20           380           48           اللحام المتقدم\n"
                         "     20           240           30           صيانة المضخات", header)
    assert more.startswith("الدورة: اللحام المتقدم | عدد الساعات: 48")


def test_a_pdf_cover_grid_and_plain_text_are_read_right():
    from ingest.extract import pdf_tables
    cover = ("     الموارد البشرية        القسم          HR-D07       رقم الوثيقة\n"
             "     2025-01-01             التاريخ        2            الإصدار")
    assert pdf_tables(cover)[0] == "رقم الوثيقة: HR-D07 | القسم: الموارد البشرية\nالإصدار: 2 | التاريخ: 2025-01-01"
    prose = "الإجازة السنوية 21 يوم عمل في السنة، وترتفع إلى 30 يوما بعد 10 سنوات خدمة.\n     للسنة التالية."
    assert pdf_tables(prose)[0] == prose


def test_an_arabic_code_flipped_by_the_pdf_is_put_back():
    from ingest.extract import pdf_tables
    page = ("     الحالة        المبلغ (دينار)        رقم العهدة\n"
            "     ضمن المدة     250                  ع001-")
    assert pdf_tables(page)[0] == "رقم العهدة: ع-001 | المبلغ (دينار): 250 | الحالة: ضمن المدة"


def test_a_letterhead_grid_with_a_blank_line_between_its_rows_is_read_as_a_grid():
    from ingest.extract import pdf_tables
    page = (" Ref         IN/2026/0020                      Date            2026-05-10\n\n"
            " Sender      Partner X                         Type            Incoming letter\n\n\n"
            "Subject: Partner X follow-up letter")
    assert pdf_tables(page)[0].startswith("Ref: IN/2026/0020 | Date: 2026-05-10\nSender: Partner X | Type: Incoming letter")
