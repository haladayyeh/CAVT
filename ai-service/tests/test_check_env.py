# ai-service/tests/test_check_env.py
"""From the ai-service folder: python -m pytest tests/test_check_env.py"""
from ingest import check_env


def test_a_missing_library_is_named_with_the_command(monkeypatch, capsys):
    real = check_env.library_works
    monkeypatch.setattr(check_env, "library_works",
                        lambda name: "not installed" if name == "pymupdf" else real(name))
    assert check_env.main() == 1
    out = capsys.readouterr().out
    assert "MISS  pymupdf" in out and "pip install" in out


def test_missing_arabic_data_and_datasets_are_reported(monkeypatch, tmp_path):
    monkeypatch.setattr(check_env.shutil, "which", lambda name: name)
    monkeypatch.setattr(check_env, "tesseract_languages", lambda: {"eng"})
    (tmp_path / "CAVT_Dummy_Dataset").mkdir()
    (tmp_path / "CAVT_Dummy_Dataset" / "manifest.csv").write_text("doc_id\n")
    lines, _, system = check_env.check(tmp_path)
    assert "tesseract-ocr-ara" in system and "tesseract-ocr-osd" in system
    assert "OK    CAVT_Dummy_Dataset/manifest.csv" in lines
    assert "MISS  CAVT_Hard_Set/manifest.csv" in lines
