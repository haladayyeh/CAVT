# ai-service/tests/test_run_ingest_clean.py
"""From the ai-service folder: python -m pytest tests/test_run_ingest_clean.py

The SQLite index (run_ingest.py) does the same two things as the PostgreSQL loader (ingest.py):
lines that stand on many documents are not embedded (but are stored), and a page that OCR read
too badly gets no chunks and is listed for review. No model and no tesseract are needed.
"""
import csv

import pytest
from docx import Document

from ingest import index, quality, run_ingest
from tests.test_extract import make_pdf
from tests.test_ocr import FakeTools, tsv

HEADER = "المؤسسة التجريبية للتدريب التقني"
NOTICE = "بيانات اختبار مصطنعة: لا تمثل أي جهة أو شخص حقيقي"


class Recorder:
    """An embedding model that only remembers what it was asked to embed."""

    def __init__(self):
        self.texts = []

    def passages(self, texts):
        self.texts.extend(texts)
        return [[0.0, 1.0] for _ in texts]

    def query(self, text):
        return [0.0, 1.0]


def write_docx(path, *lines):
    document = Document()
    for line in lines:
        document.add_paragraph(line)
    document.save(path)


def write_manifest(root, rows):
    with (root / "manifest.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["doc_id", "path", "title"])
        writer.writeheader()
        writer.writerows(rows)


def letters(root, count, start=0):
    """count short documents that all open with the same two lines."""
    root.mkdir(parents=True, exist_ok=True)
    rows = []
    for i in range(start, start + count):
        write_docx(root / f"D{i}.docx", HEADER, NOTICE, f"نص خاص بالوثيقة رقم {i} عن موضوع مختلف تماما هنا")
        rows.append({"doc_id": f"D{i}", "path": f"D{i}.docx", "title": f"وثيقة {i}"})
    return rows


def run(root, db, **options):
    return run_ingest.run(root, db, cache_dir=None, rules=[], **options)


def stored_texts(db):
    return [text for (text,) in index.connect(db).execute("SELECT text FROM chunks")]


def test_lines_on_many_documents_are_not_embedded_but_are_stored(tmp_path):
    root = tmp_path / "CAVT_Dummy_Dataset"
    write_manifest(root, letters(root, 25))
    model = Recorder()
    summary = run(root, tmp_path / "i.db", embedder=model)
    assert summary["indexed"] == 25 and not summary["failed"]
    assert len(model.texts) == 25
    assert all(HEADER not in text and NOTICE not in text for text in model.texts)
    assert all("نص خاص بالوثيقة" in text for text in model.texts)
    stored = stored_texts(tmp_path / "i.db")
    assert all(HEADER in text and NOTICE in text for text in stored)        # chunks.text stays whole


def test_a_small_set_is_embedded_as_it_is(tmp_path):
    root = tmp_path / "CAVT_Dummy_Dataset"
    write_manifest(root, letters(root, 3))
    model = Recorder()
    run(root, tmp_path / "i.db", embedder=model)
    assert all(HEADER in text for text in model.texts)


def test_a_file_read_again_is_judged_with_the_files_left_as_they_were(tmp_path):
    root = tmp_path / "CAVT_Dummy_Dataset"
    rows = letters(root, 25)
    write_manifest(root, rows)
    db = tmp_path / "i.db"
    run(root, db, embedder=Recorder())
    write_docx(root / "D7.docx", HEADER, NOTICE, "نص جديد تماما لهذه الوثيقة فقط")     # one file changed
    model = Recorder()
    again = run(root, db, embedder=model)
    assert (again["indexed"], again["skipped"]) == (1, 24)
    assert len(model.texts) == 1 and HEADER not in model.texts[0] and "نص جديد" in model.texts[0]


def scan_dataset(tmp_path, monkeypatch):
    root = tmp_path / "CAVT_Dummy_Dataset"
    root.mkdir()
    make_pdf(root / "scan.pdf", [""], image_on={1})
    write_manifest(root, [{"doc_id": "D1", "path": "scan.pdf", "title": "scan"}])
    FakeTools(output=tsv((1, 90, "إجازة"), (1, 80, "سنوية"))).patch(monkeypatch)     # read at 85
    return root


def test_a_page_read_too_badly_gets_no_chunks_and_is_listed(tmp_path, monkeypatch, capsys):
    root = scan_dataset(tmp_path, monkeypatch)
    monkeypatch.setattr(quality, "MIN_CONF", 95)
    summary = run(root, tmp_path / "i.db", embedder=Recorder())
    assert summary["review"] == [["D1", "scan", [1], 85.0]]
    assert summary["totals"]["chunks"] == 0 and summary["totals"]["vectors"] == 0
    assert summary["totals"]["documents with unread pages"] == 1          # kept as a page, marked unread
    assert "REVIEW D1" in capsys.readouterr().err
    again = run(root, tmp_path / "i.db", embedder=Recorder())             # still listed, never "unchanged"
    assert again["skipped"] == 0 and again["review"] == summary["review"]


def test_a_readable_scan_is_indexed_and_not_listed(tmp_path, monkeypatch):
    root = scan_dataset(tmp_path, monkeypatch)
    summary = run(root, tmp_path / "i.db", embedder=Recorder())
    assert summary["review"] == [] and summary["totals"]["chunks"] == 1


def test_a_new_index_version_rebuilds_without_force(tmp_path, monkeypatch):
    root = tmp_path / "CAVT_Dummy_Dataset"
    write_manifest(root, letters(root, 3))
    db = tmp_path / "i.db"
    monkeypatch.setattr(run_ingest, "INDEX_VERSION", "before the fix")
    assert run(root, db, embedder=Recorder())["indexed"] == 3
    assert run(root, db, embedder=Recorder())["skipped"] == 3             # nothing changed: nothing read
    monkeypatch.undo()
    rebuilt = run(root, db, embedder=Recorder())
    assert (rebuilt["indexed"], rebuilt["skipped"]) == (3, 0)             # the code changed: read again


def test_the_summary_line_lists_what_needs_review(tmp_path, monkeypatch, capsys):
    summary = {"indexed": 1, "skipped": 0, "failed": [], "review": [["D1", "scan", [1, 2], 42.0]],
               "seconds": 0.1, "totals": {"chunks": 0}}
    monkeypatch.setattr(run_ingest, "run", lambda *args, **options: summary)
    assert run_ingest.main(["--dataset", str(tmp_path), "--db", str(tmp_path / "i.db"), "--no-vectors"]) == 0
    out = capsys.readouterr().out
    assert "NEEDS MANUAL REVIEW (1):" in out and "D1  scan  pages [1, 2]  lowest confidence 42.0" in out


def test_a_missing_model_stops_the_run_before_any_file_is_read(tmp_path, monkeypatch, capsys):
    class NoModel:
        def passages(self, texts):
            raise ImportError("no sentence-transformers")

    monkeypatch.setattr(run_ingest, "Embedder", NoModel)
    monkeypatch.setattr(run_ingest, "run", lambda *args, **options: pytest.fail("files were read first"))
    assert run_ingest.main(["--dataset", str(tmp_path), "--db", str(tmp_path / "i.db")]) == 2
    assert "embedding model could not be loaded" in capsys.readouterr().err


def test_an_answer_key_folder_is_refused_before_the_model_is_loaded(tmp_path, monkeypatch, capsys):
    secret = tmp_path / "_answer_key"
    secret.mkdir()

    class MustNotLoad:
        def passages(self, texts):
            pytest.fail("the model was loaded for a refused folder")

    monkeypatch.setattr(run_ingest, "Embedder", MustNotLoad)
    assert run_ingest.main(["--dataset", str(secret), "--db", str(tmp_path / "x.db")]) == 1
    assert "refusing to read from answer_key" in capsys.readouterr().err
