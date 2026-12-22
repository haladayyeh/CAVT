# ai-service/tests/test_ocr.py
"""From the ai-service folder: python -m pytest tests/test_ocr.py

tesseract is faked. PyMuPDF and Pillow are real: they draw tiny generated PDFs.
"""
import io
import json
import os
import sys

import pytest
from docx import Document

pytesseract = pytest.importorskip("pytesseract")
pytest.importorskip("pymupdf")
Image = pytest.importorskip("PIL.Image")

from ingest import ocr  # noqa: E402
from ingest.extract import extract_pages  # noqa: E402
from tests.test_extract import make_pdf, tiny_png  # noqa: E402

HEADER = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext"


def tsv(*words):
    """words = (line number, confidence, text)"""
    rows = [HEADER, "1\t1\t0\t0\t0\t0\t0\t0\t9\t9\t-1\t"]
    rows += [f"5\t1\t1\t1\t{line}\t{i}\t0\t0\t9\t9\t{conf}\t{text}"
             for i, (line, conf, text) in enumerate(words, start=1)]
    return "\n".join(rows) + "\n"


class FakeTools:
    """Stands in for pytesseract: returns TSV for whatever image it is given."""

    def __init__(self, output=None, languages=("ara", "eng", "osd"), rotate=0):
        self.output = output or tsv((1, 90, "مرحبا"), (1, 70, "بكم"))
        self.languages, self.rotate = list(languages), rotate
        self.calls = []  # (kind, image size, config)

    def get_languages(self, config=""):
        return self.languages

    def image_to_data(self, image, lang=None, config="", timeout=0, **options):
        assert lang == "ara+eng" and timeout
        self.calls.append(("data", image.size, config))
        return self.output(image, config) if callable(self.output) else self.output

    def image_to_osd(self, image, config="", timeout=0, **options):
        assert timeout
        self.calls.append(("osd", image.size, config))
        return f"Page number: 0\nRotate: {self.rotate}\n"

    def patch(self, monkeypatch):
        for name in ("get_languages", "image_to_data", "image_to_osd"):
            monkeypatch.setattr(pytesseract, name, getattr(self, name))
        return self


def install(monkeypatch, **options):
    tools = FakeTools(**options).patch(monkeypatch)
    tools.rendered = []
    real = ocr._render

    def render(document, number, dpi):
        tools.rendered.append(number)
        return real(document, number, dpi)

    monkeypatch.setattr(ocr, "_render", render)
    return tools


def scanned(count):
    return [{"page": n, "text": "", "ocr_conf": None, "needs_ocr": True, "has_images": True}
            for n in range(1, count + 1)]


@pytest.fixture
def pdf(tmp_path):
    path = tmp_path / "scan.pdf"
    make_pdf(path, [f"page {n}" for n in range(1, 11)])
    return path


def test_confidence_and_lines_are_parsed():
    text, confidences = ocr.parse_tsv(
        tsv((1, 90, "مرحبا"), (1, 70, "بكم"), (2, -1, "x"), (2, 50, " "), (2, 80, "3,000")))
    assert text == "مرحبا بكم\n3,000"
    assert confidences == [90.0, 70.0, 80.0]


def test_pdf_page_gets_text_and_mean_confidence(pdf, monkeypatch):
    install(monkeypatch)
    before = scanned(1)
    after = ocr.run_ocr_on_pages(pdf, before)
    assert (after[0]["text"], after[0]["ocr_conf"], after[0]["needs_ocr"]) == ("مرحبا بكم", 80.0, False)
    assert before[0]["needs_ocr"] and before[0]["text"] == ""  # input is not changed


def test_only_marked_pages_are_drawn_at_the_asked_dpi(pdf, monkeypatch):
    tools = install(monkeypatch)
    pages = scanned(10)
    pages[0]["needs_ocr"] = False
    result = ocr.run_ocr_on_pages(pdf, pages, dpi=200)
    assert tools.rendered == list(range(2, 11))
    assert not any(p["needs_ocr"] for p in result)
    assert any("--dpi 200" in config for _, _, config in tools.calls)


@pytest.mark.parametrize("max_pages, expected", [(None, [1, 2, 3, 4, 5]), (2, [1, 2]), (0, [])])
def test_max_pages_cap(pdf, monkeypatch, max_pages, expected):
    tools = install(monkeypatch)
    result = ocr.run_ocr_on_pages(pdf, scanned(5), max_pages=max_pages)
    assert tools.rendered == expected
    assert [p["page"] for p in result if not p["needs_ocr"]] == expected


def test_short_docx_without_pictures_is_skipped(tmp_path, monkeypatch):
    tools = install(monkeypatch)
    doc = Document()
    doc.add_paragraph("ملحق")
    doc.save(tmp_path / "a.docx")
    pages = extract_pages(tmp_path / "a.docx")
    assert ocr.run_ocr_on_pages(tmp_path / "a.docx", pages) == pages
    forced = [{**pages[0], "needs_ocr": True}]  # even if a caller marks it
    assert ocr.run_ocr_on_pages(tmp_path / "a.docx", forced) == forced
    assert tools.calls == []


def test_docx_picture_text_is_added_after_the_typed_text(tmp_path, monkeypatch):
    install(monkeypatch)
    doc = Document()
    doc.add_paragraph("ملحق")
    doc.add_picture(io.BytesIO(tiny_png()))
    doc.save(tmp_path / "a.docx")
    result = ocr.run_ocr_on_pages(tmp_path / "a.docx", extract_pages(tmp_path / "a.docx"))
    assert result[0]["text"] == "ملحق\nمرحبا بكم"
    assert result[0]["ocr_conf"] == 80.0 and not result[0]["needs_ocr"]


def test_see_through_pictures_are_put_on_white():
    buffer = io.BytesIO()
    Image.new("RGBA", (4, 4), (0, 0, 0, 0)).save(buffer, "PNG")
    pictures = ocr._open_pictures([(".png", buffer.getvalue()), (".emf", b"x"), (".png", b"broken")])
    assert [p.getextrema() for p in pictures] == [(255, 255)]


@pytest.mark.parametrize("folder", ["answer_key", "_answer_key"], ids=["plain", "underscore"])
def test_secret_folder_is_blocked(tmp_path, monkeypatch, folder):
    tools = install(monkeypatch)
    secret = tmp_path / "CAVT_Hard_Set" / folder / "scan.pdf"
    secret.parent.mkdir(parents=True)
    make_pdf(secret, ["x"])
    with pytest.raises(ValueError):
        ocr.run_ocr_on_pages(secret, scanned(1))
    assert tools.calls == [] and tools.rendered == []


def test_a_killed_page_keeps_needs_ocr_and_the_others_continue(pdf, monkeypatch):
    seen = []

    def output(image, config):
        seen.append(1)
        if len(seen) == 1:
            raise pytesseract.TesseractError(-9, "killed")
        return tsv((1, 95, "نص"))

    install(monkeypatch, output=output)
    result = ocr.run_ocr_on_pages(pdf, scanned(2))
    assert [p["needs_ocr"] for p in result] == [True, False]
    assert result[0]["ocr_conf"] is None


def test_missing_arabic_data_is_a_clear_error(pdf, monkeypatch):
    install(monkeypatch, languages=("eng",))
    with pytest.raises(RuntimeError, match="ara"):
        ocr.run_ocr_on_pages(pdf, scanned(1))


def test_a_missing_library_is_a_clear_error(pdf, monkeypatch):
    monkeypatch.setitem(sys.modules, "pymupdf", None)
    with pytest.raises(RuntimeError, match="pip install"):
        ocr.run_ocr_on_pages(pdf, scanned(1))


def test_the_thread_limit_is_only_for_tesseract(pdf, monkeypatch):
    monkeypatch.delenv("OMP_THREAD_LIMIT", raising=False)
    inside = []

    def output(image, config):
        inside.append(os.environ.get("OMP_THREAD_LIMIT"))
        return tsv((1, 95, "نص"))

    install(monkeypatch, output=output)
    ocr.run_ocr_on_pages(pdf, scanned(1))
    assert inside and set(inside) == {"1"} and "OMP_THREAD_LIMIT" not in os.environ


def test_a_turned_page_is_turned_back_and_read_again(pdf, monkeypatch):
    def output(image, config):
        upright = image.width > image.height  # the fake page is right only when turned
        return tsv((1, 95, "صحيح")) if upright else tsv((1, 20, "xx"))

    install(monkeypatch, output=output, rotate=90)
    page = ocr.run_ocr_on_pages(pdf, scanned(1))[0]
    assert (page["text"], page["ocr_conf"]) == ("صحيح", 95.0)


def test_turning_is_clockwise():
    image = Image.new("L", (3, 2), 0)
    image.putpixel((0, 0), 255)  # top left
    assert ocr.turn_clockwise(image, 90).getpixel((1, 0)) == 255    # top right
    assert ocr.turn_clockwise(image, 180).getpixel((2, 1)) == 255   # bottom right
    assert ocr.turn_clockwise(image, 270).getpixel((0, 2)) == 255   # bottom left


def test_a_smaller_copy_wins_when_tesseract_is_surer_of_it(pdf, monkeypatch):
    full = []

    def output(image, config):
        full.append(image.width)
        small = image.width < full[0]
        return tsv((1, 95, "واضح")) if small else tsv((1, 70, "مشوش"))

    tools = install(monkeypatch, output=output)
    assert ocr.run_ocr_on_pages(pdf, scanned(1))[0]["text"] == "واضح"
    reads = [config for kind, _, config in tools.calls if kind == "data"]
    assert any("--dpi 200" in config for config in reads)
    assert not any("--dpi 150" in config for config in reads)  # stops when sharp


def test_a_smaller_copy_that_loses_words_is_not_kept(pdf, monkeypatch):
    full = []

    def output(image, config):
        full.append(image.width)
        if image.width < full[0]:
            return tsv((1, 99, "وحيدة"))
        return tsv(*[(1, 85, f"كلمة{i}") for i in range(10)])

    install(monkeypatch, output=output)
    assert ocr.run_ocr_on_pages(pdf, scanned(1))[0]["text"].startswith("كلمة0")


def test_cleaning_is_kept_only_when_it_reads_better(monkeypatch, pdf):
    pytest.importorskip("cv2")

    def output(image, config):  # only the black and white copy reads well
        cleaned = len(image.getcolors(256) or range(999)) <= 2
        return tsv((1, 85, "نظيف")) if cleaned else tsv((1, 40, "مشوش"))

    install(monkeypatch, output=output)
    assert ocr.run_ocr_on_pages(pdf, scanned(1))[0]["text"] == "نظيف"


def test_an_unchanged_file_is_not_read_twice(monkeypatch, pdf, tmp_path):
    tools = install(monkeypatch)
    first = ocr.run_ocr_on_pages(pdf, scanned(2), cache_dir=tmp_path / "cache")
    used = len(tools.calls)
    second = ocr.run_ocr_on_pages(pdf, scanned(2), cache_dir=tmp_path / "cache")
    assert second == first and len(tools.calls) == used

    make_pdf(pdf, ["changed", "changed"])
    ocr.run_ocr_on_pages(pdf, scanned(2), cache_dir=tmp_path / "cache")
    assert len(tools.calls) > used


def test_a_stopped_run_keeps_the_finished_batches(monkeypatch, pdf, tmp_path):
    def output(image, config):
        if len(tools.rendered) == 4:
            raise KeyboardInterrupt
        return tsv((1, 95, "نص"))

    tools = install(monkeypatch, output=output)
    with pytest.raises(KeyboardInterrupt):
        ocr.run_ocr_on_pages(pdf, scanned(6), batch_size=2, cache_dir=tmp_path / "cache")
    saved = json.loads(next((tmp_path / "cache").glob("*.json")).read_text(encoding="utf-8"))
    assert sorted(saved) == ["1", "2"]


def test_broken_arabic_in_a_pdf_is_read_by_ocr(monkeypatch, pdf):
    from ingest import pipeline
    broken = [{"page": 1, "text": "العرض األقل سعرا", "ocr_conf": None, "needs_ocr": False,
               "has_images": False}]
    monkeypatch.setattr(pipeline, "extract_pages", lambda path: broken)
    install(monkeypatch, output=tsv((1, 95, "العرض"), (1, 95, "الأقل"), (1, 95, "سعرا")))
    result = pipeline.process_file(pdf)
    assert result["pages"][0]["text"] == "العرض الأقل سعرا"


def test_the_page_mode_that_reads_better_wins(monkeypatch, pdf):
    """Mode 4 (columns) and mode 6 (one block) read the same page differently."""
    def output(image, config):
        return tsv(*[(1, 88, f"كلمة{i}") for i in range(12)]) if "--psm 4" in config \
            else tsv(*[(1, 88, f"خطأ{i}") for i in range(5)])

    install(monkeypatch, output=output)
    assert ocr.run_ocr_on_pages(pdf, scanned(1))[0]["text"].startswith("كلمة0")


def test_a_reading_of_noise_does_not_beat_a_clean_one(monkeypatch, pdf):
    """Many unsure "words" must not win over fewer sure ones."""
    noise = tsv(*[(1, 30, f"x{i}") for i in range(40)])
    clean = tsv(*[(1, 90, f"كلمة{i}") for i in range(5)])
    install(monkeypatch, output=lambda image, config: noise if "--psm 6" in config else clean)
    assert ocr.run_ocr_on_pages(pdf, scanned(1))[0]["text"].startswith("كلمة0")


def test_score_prefers_sure_words():
    assert ocr._score([95.0] * 10) > ocr._score([95.0] * 3)
    assert ocr._score([90.0] * 6) > ocr._score([30.0] * 40)
    assert ocr._score([]) == 0


def test_score_does_not_let_a_sea_of_unsure_words_win():
    """What a shadowed scan gave: 1,000 words at 40 and 220 at 70 beat a true reading of 40 words at 90."""
    noise = [40.0] * 1000 + [70.0] * 220
    true_reading = [90.0] * 40
    assert ocr._score(true_reading) > ocr._score(noise)
    assert ocr._score([90.0] * 40) > ocr._score([90.0] * 20)      # more sure words still win


def test_a_wrong_turn_guessed_from_noise_does_not_stop_the_cleaned_copy_of_the_upright_page(monkeypatch, pdf):
    """A shadowed page read as noise: tesseract guesses it is turned and the noise of the turned copy looks a
    little better. The black and white copy of the page as it came is the one that reads."""
    pytest.importorskip("cv2")

    def output(image, config):
        black_and_white = len(image.getcolors(256) or range(999)) <= 2
        turned = image.width > image.height
        if black_and_white and not turned:
            return tsv((1, 85, "نظيف"))
        if turned:
            return tsv(*[(1, 65, f"x{i}") for i in range(12)] + [(1, 20, f"y{i}") for i in range(60)])
        return tsv(*[(1, 20, f"z{i}") for i in range(80)])

    install(monkeypatch, output=output, rotate=90)
    page = ocr.run_ocr_on_pages(pdf, scanned(1))[0]
    assert (page["text"], page["ocr_conf"]) == ("نظيف", 85.0)
