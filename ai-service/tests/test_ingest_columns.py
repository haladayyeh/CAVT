# ai-service/tests/test_ingest_columns.py
"""The loader must write the columns that access control reads.

Without classification_level every document counts as unclassified and only the admin sees it
(backend Security/AccessPolicy.cs), so a lost column breaks search for every other user.
"""
from tests.test_ingest_db import ingest  # noqa: F401  (pytest fixture)

ACCESS_COLUMNS = {"classification_level", "department", "status", "owner", "tags", "uploaded_by"}


def test_loader_writes_access_columns(ingest):  # noqa: F811
    module, _ = ingest
    assert ACCESS_COLUMNS <= set(module.DOC_COLUMNS)


def test_a_refused_record_does_not_undo_the_others(ingest, tmp_path):  # noqa: F811
    """One record the database refuses is reported and skipped; the rest are still saved."""
    import sys

    import pytest

    from tests.test_ingest_db import LONG_LINE, write_jsonl

    module, conn = ingest
    refused = type("ForeignKeyViolation", (Exception,), {})
    sys.modules["psycopg"].Error = Exception
    real_execute = conn.execute

    def execute(sql, values):
        if sql.startswith("INSERT INTO documents") and values[0] == "2":
            raise refused("supersedes_id is not present")
        real_execute(sql, values)

    conn.execute = execute
    with pytest.raises(SystemExit, match="1 record"):
        module.main(write_jsonl(tmp_path,
                                {"id": "1", "title": "a", "text": LONG_LINE},
                                {"id": "2", "title": "b", "text": LONG_LINE, "supersedes_id": "9"},
                                {"id": "3", "title": "c", "text": LONG_LINE}))
    saved = [values[0] for values in conn.rows("INSERT INTO documents")]
    assert saved == ["1", "3"]
