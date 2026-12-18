# ai-service/tests/test_ingest_db.py
"""From the ai-service folder: python -m pytest tests/test_ingest_db.py

Runs ingest.ingest without Postgres or an embedding model: psycopg and app.* are faked.
"""
import contextlib
import importlib
import json
import sys
import types

import pytest

from tests.test_extract import LONG_LINE, make_pdf, save_docx
from tests.test_ocr import FakeTools, tsv


class FakeConnection:
    def __init__(self):
        self.calls = []

    def __enter__(self):
        return self

    def __exit__(self, *error):
        return False

    def execute(self, sql, values):
        self.calls.append((sql, values))

    @contextlib.contextmanager
    def transaction(self):
        yield self

    def rows(self, start):
        return [values for sql, values in self.calls if sql.startswith(start)]


@pytest.fixture
def ingest(monkeypatch, tmp_path):
    conn = FakeConnection()
    psycopg = types.SimpleNamespace(connect=lambda url: conn)
    config = types.SimpleNamespace(DATABASE_URL="fake")
    embeddings = types.SimpleNamespace(embed=lambda texts: [[0.0, 1.0] for _ in texts])
    app = types.SimpleNamespace(config=config, embeddings=embeddings)
    for name, module in {"psycopg": psycopg, "app": app, "app.config": config,
                         "app.embeddings": embeddings}.items():
        monkeypatch.setitem(sys.modules, name, module)
    monkeypatch.delitem(sys.modules, "ingest.ingest", raising=False)

    FakeTools(output=tsv((1, 90, "إجازة"), (1, 80, "سنوية"))).patch(monkeypatch)
    module = importlib.import_module("ingest.ingest")
    monkeypatch.setattr(module, "OCR_CACHE", tmp_path / "cache")
    yield module, conn
    sys.modules.pop("ingest.ingest", None)


def write_jsonl(folder, *records):
    path = folder / "documents.jsonl"
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records),
                    encoding="utf-8")
    return str(path)


def test_text_docx_and_scanned_records(ingest, tmp_path):
    module, conn = ingest
    save_docx(tmp_path / "a.docx", LONG_LINE)
    make_pdf(tmp_path / "scan.pdf", [""], image_on={1})
    module.main(write_jsonl(
        tmp_path,
        {"id": "1", "title": "text", "text": LONG_LINE, "department": "HR", "unknown": 1},
        {"id": "2", "title": "word", "file": "a.docx", "lang": "ar"},
        {"id": "3", "title": "scan", "file": "scan.pdf"}))

    documents = conn.rows("INSERT INTO documents")
    assert documents[0] == ["1", "text", "HR", None]  # permissions columns come from the record
    assert documents[2] == ["3", "scan", 0.85]  # 0-1 in the database
    chunks = conn.rows("INSERT INTO chunks")
    assert [(c[0], c[1], c[2], c[5]) for c in chunks] == [
        ("1", 0, 1, None), ("2", 0, 1, None), ("3", 0, 1, 0.85)]
    assert chunks[2][3] == "[scan | - | - | - | -]\nإجازة سنوية" and chunks[1][4] == "ar"


def test_old_chunks_are_removed_before_new_ones(ingest, tmp_path):
    module, conn = ingest
    module.main(write_jsonl(tmp_path, {"id": "1", "title": "t", "text": LONG_LINE}))
    order = [sql.split()[0] + " " + sql.split()[2] for sql, _ in conn.calls]
    assert order == ["INSERT documents", "DELETE chunks", "INSERT chunks"]


def test_a_bad_file_is_reported_and_the_rest_continue(ingest, tmp_path, capsys):
    module, conn = ingest
    secret = tmp_path / "_answer_key"
    secret.mkdir()
    save_docx(secret / "truth.docx", LONG_LINE)
    records = write_jsonl(tmp_path,
                          {"id": "1", "title": "secret", "file": "_answer_key/truth.docx"},
                          {"id": "2", "title": "gone", "file": "gone.pdf"},
                          {"id": "3", "title": "fine", "text": LONG_LINE})
    with pytest.raises(SystemExit, match="2 record"):
        module.main(records)
    assert [row[0] for row in conn.rows("INSERT INTO documents")] == ["3"]
    assert "FAIL secret: refusing to read from answer_key" in capsys.readouterr().out


UPLOAD = "/SharedFolders/_PendingReview/EmployeeUpload_2026-12"
LETTER = {"id": "L1", "title": "كتاب وارد", "direction": "incoming", "doc_date": "2026-09-01",
          "text": "نرجو التكرم بالرد قبل 2026-10-15 لاستكمال الإجراءات. " + LONG_LINE}
NEW_FILE = {"id": "U1", "title": "تقرير برنامج الميكاترونكس", "folder_path": UPLOAD,
            "text": "تقرير تدريب للدفعة الثالثة. " + LONG_LINE}


def test_letters_get_reply_status_and_uploads_get_a_filing_suggestion(ingest, tmp_path):
    module, conn = ingest
    module.main(write_jsonl(tmp_path, LETTER, NEW_FILE))

    document = conn.rows("INSERT INTO documents")[0]
    assert "pending" in document and "2026-10-15" in document
    assert "ON CONFLICT (id) DO UPDATE" in [s for s, _ in conn.calls if "INTO documents" in s][0]
    actions = conn.rows("INSERT INTO pending_actions")
    assert len(actions) == 1
    doc_id, payload, proposer = actions[0][:3]
    assert (doc_id, proposer) == ("U1", "ingest")
    assert json.loads(payload)["suggestedFolder"] == "/SharedFolders/Training/Reports"
    assert conn.rows("DELETE FROM pending_actions") == [["U1", "ingest"]]  # an older open suggestion goes first


def test_a_reviewed_suggestion_is_not_made_again(ingest, tmp_path):
    module, conn = ingest
    module.main(write_jsonl(tmp_path, NEW_FILE))
    sql = [s for s, _ in conn.calls if s.startswith("INSERT INTO pending_actions")][0]
    assert "NOT EXISTS" in sql and "status <> 'pending'" in sql


def test_dry_run_reads_everything_and_writes_nothing(ingest, tmp_path, capsys):
    module, conn = ingest
    module.main(write_jsonl(tmp_path, LETTER, NEW_FILE), dry_run=True)
    assert conn.calls == []
    out = capsys.readouterr().out
    assert "reply=pending due=2026-10-15" in out
    assert "file -> /SharedFolders/Training/Reports" in out
    assert "dry run: 2 read, 1 filing suggestion(s), nothing written" in out
