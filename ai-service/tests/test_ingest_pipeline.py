# ai-service/tests/test_ingest_pipeline.py
"""From the ai-service folder: python -m pytest tests/test_ingest_pipeline.py

End to end on small generated files. pdftotext and pdfimages are real; tesseract is
faked, so no dataset and no OCR models are needed.
"""
import importlib.util
import io
import json
from pathlib import Path

import pytest
from docx import Document

from ingest import pipeline
from tests.test_extract import LONG_LINE, make_pdf, save_docx, tiny_png
from tests.test_ocr import FakeTools, tsv

SMOKE_SCRIPT = Path(__file__).resolve().parents[2] / "eval" / "eval_retrieval_smoke.py"
OCR_WORDS = tsv((1, 95, "إجازة"), (1, 95, "الموظف"), (1, 95, "السنوية"))


@pytest.fixture
def ocr_tools(monkeypatch):
    return FakeTools(output=OCR_WORDS).patch(monkeypatch)


@pytest.fixture
def dataset(tmp_path):
    root = tmp_path / "CAVT_Dummy_Dataset"
    (root / "DIWAN").mkdir(parents=True)
    (root / "_answer_key").mkdir()

    doc = Document()
    doc.add_paragraph("إجراء المشتريات المعتمد في الكلية")
    table = doc.add_table(rows=2, cols=2)
    for cell, value in zip(table._cells, ["الدور", "الحد", "رئيس القسم", "3,000"]):
        cell.text = value
    doc.save(root / "DIWAN" / "buy.docx")

    picture = Document()
    picture.add_paragraph("ملحق")
    picture.add_picture(io.BytesIO(tiny_png()))
    picture.save(root / "DIWAN" / "picture.docx")

    save_docx(root / "DIWAN" / "short.docx", "ملحق")
    make_pdf(root / "DIWAN" / "scan.pdf", [""], image_on={1})
    save_docx(root / "_answer_key" / "truth.docx", LONG_LINE)
    (root / "manifest.csv").write_text(
        "doc_id,path,department\n"
        "D1,DIWAN/buy.docx,Finance\n"
        "D2,DIWAN/picture.docx,HR\n"
        "D3,DIWAN/short.docx,HR\n"
        "D4,DIWAN/scan.pdf,HR\n"
        "D5,_answer_key/truth.docx,HR\n", encoding="utf-8")
    return root


def test_extract_ocr_chunk_end_to_end(dataset, ocr_tools):
    documents = pipeline.manifest_documents(dataset / "manifest.csv")
    assert [d["name"] for d in documents] == [
        "DIWAN/buy.docx", "DIWAN/picture.docx", "DIWAN/short.docx", "DIWAN/scan.pdf"]
    results = {r["source"]: r for _, r, error in pipeline.run_manifest(documents) if not error}
    assert len(results) == 4

    buy = results["DIWAN/buy.docx"]["chunks"]
    assert "الدور: رئيس القسم | الحد: 3,000" in buy[0]["text"] and buy[0]["ocr_conf"] is None
    assert results["DIWAN/scan.pdf"]["chunks"][0]["text"] == "إجازة الموظف السنوية"
    assert results["DIWAN/scan.pdf"]["chunks"][0]["ocr_conf"] == 95.0
    assert results["DIWAN/picture.docx"]["chunks"][0]["text"] == "ملحق\nإجازة الموظف السنوية"
    assert results["DIWAN/short.docx"]["chunks"][0]["ocr_conf"] is None
    # OCR ran only for the scanned page and the short .docx that has a picture
    # (each page is read in the two page modes, so 2 pages make 4 readings)
    assert sum(kind == "data" for kind, _, _ in ocr_tools.calls) == 4


@pytest.mark.parametrize("options", [{"ocr": False}, {"max_ocr_pages": 0}], ids=["off", "cap0"])
def test_ocr_can_be_switched_off_or_capped(dataset, ocr_tools, options):
    result = pipeline.process_file(dataset / "DIWAN" / "scan.pdf", **options)
    assert result["chunks"] == [] and result["pages"][0]["needs_ocr"]
    assert ocr_tools.calls == []


def test_manifest_summary_is_one_read_only_line(dataset, ocr_tools, capsys):
    before = sorted(p.relative_to(dataset) for p in dataset.rglob("*"))
    assert pipeline.main(["--manifest", str(dataset / "manifest.csv")]) == 0
    assert capsys.readouterr().out == (
        "files: 4 | pages: 4 | chunks: 4 | OCR pages: 2 | still need OCR: 0 | "
        "empty pages: 0 | failed: 0\n")
    assert sorted(p.relative_to(dataset) for p in dataset.rglob("*")) == before


def test_limit_and_a_missing_file(dataset, ocr_tools, capsys):
    (dataset / "DIWAN" / "picture.docx").unlink()
    assert pipeline.main(["--manifest", str(dataset / "manifest.csv"), "--limit", "2"]) == 1
    output = capsys.readouterr()
    assert output.out.startswith("files: 1 |") and "failed: 1" in output.out
    assert "file not found: DIWAN/picture.docx" in output.err


def test_secret_folder_is_blocked(dataset, capsys):
    secret = dataset / "_answer_key" / "truth.docx"
    with pytest.raises(ValueError):
        pipeline.process_file(secret)
    assert pipeline.main(["--manifest", str(secret.parent / "manifest.csv")]) == 1
    assert "answer_key" in capsys.readouterr().err


# ---- eval/eval_retrieval_smoke.py ----

def load_smoke():
    if not SMOKE_SCRIPT.exists():  # inside the ai container only ai-service/ is copied
        pytest.skip("eval/eval_retrieval_smoke.py is outside this folder")
    spec = importlib.util.spec_from_file_location("eval_retrieval_smoke", SMOKE_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_questions(path, rows):
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
                    encoding="utf-8")
    return path


def test_smoke_report(dataset, ocr_tools, tmp_path, capsys):
    questions = write_questions(tmp_path / "q.jsonl", [
        {"question": "قديش حد رئيس القسم بالمشتريات؟", "expected_doc_ids": ["D1"]},
        {"question": "إجازة الموظف السنوية", "expected_doc_ids": ["D4"]},
        {"question": "موعد امتحان الفيزياء", "expected_doc_ids": []},
    ])
    code = load_smoke().main(["--manifest", str(dataset / "manifest.csv"),
                              "--questions", str(questions)])
    report = capsys.readouterr().out
    assert code == 0
    assert "files: 4 | failed: 0" in report
    assert "empty chunks: 0 (0.0%)" in report
    assert "OCR fallback pages: 2 | still need OCR: 0" in report
    assert "presentation forms 0 |" in report and "reversed lam-alef 0 |" in report
    assert "keyword coverage: 66.7% (2/3)" in report
    assert "expected document in top 5: 2/2 (100.0%), field 'expected_doc_ids'" in report


def test_smoke_aliases_ignore_shared_values_and_use_the_id_map():
    documents = [{"name": "a/x.pdf", "values": ["D1", "HR"]},
                 {"name": "a/y.pdf", "values": ["D2", "HR"]}]
    aliases = load_smoke().build_aliases(documents, [["new-7", "D2"]])
    assert aliases["d1"] == "a/x.pdf" and aliases["y"] == "a/y.pdf"
    assert aliases["new-7"] == "a/y.pdf" and "hr" not in aliases


@pytest.mark.parametrize("folder, rows, message", [
    ("plain", [{"title": "x"}], "no question field"),
    ("_answer_key", [{"question": "x"}], "answer_key"),
], ids=["unknown-field", "secret"])
def test_smoke_stops_with_a_clear_message(dataset, tmp_path, capsys, folder, rows, message):
    (tmp_path / folder).mkdir()
    questions = write_questions(tmp_path / folder / "q.jsonl", rows)
    code = load_smoke().main(["--manifest", str(dataset / "manifest.csv"),
                              "--questions", str(questions)])
    assert code == 2 and message in capsys.readouterr().err
