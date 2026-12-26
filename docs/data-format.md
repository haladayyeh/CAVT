# Data format (ingestion input)

One JSON object per line in `data/**/documents.jsonl`, made by `data/convert_cavt.py` from each set's `manifest.csv`.
Columns match the `documents` table in `db/init.sql`. Load with `python -m ingest.ingest data/cavt_dummy/documents.jsonl`.

| Field | Required | Values / notes |
|---|---|---|
| `id` | yes | UUID, stable (uuid5 of `D01`...), so citations and tests do not change; `id_map.csv` maps it back |
| `source` | yes | `diwan` or `folder` (`upload` is used by the API for files added in the UI) |
| `title` | yes | Arabic or English |
| `file` **or** `text` | yes | A Word (`.docx`) or PDF file, path relative to the jsonl (scanned pages are read with OCR), or inline text |
| `classification_level` | | **Decides access** with `department`: `0` public, `1` internal, `2` confidential, `3` restricted. Empty = not classified yet: admin only |
| `department` | | Owning department, English key: `Procurement`, `HR`, `Finance`, `Training`, `Programs`, `StudentAffairs`, ... |
| `status` | | `approved`, `draft`, `superseded` (default `unknown`). A draft is open to the owning department only |
| `version_group`, `version_label`, `supersedes_id` | | Same `version_group` = versions of one document |
| `lang` | | `ar`, `en`, `mixed` |
| `external_ref` | | DIWAN number or original path |
| `folder_path`, `doc_type`, `owner`, `tags` | | Shown with the answer and used for filing suggestions |
| `doc_date`, `due_date` | | `YYYY-MM-DD` |
| `correspondent`, `direction`, `reply_status` | | DIWAN letters. `direction`: `incoming` / `outgoing`. `reply_status`: `pending`, `replied`, `not_required`; empty = unknown, shown as uncertain |
| `uploaded_by` | | For documents a person added (the `_PendingReview` folder) |
| `classification` | | Display label only (`public`, `internal`, `restricted`): not used for access |

The rules behind the levels (who opens what) are in `backend/Cavt.Api/Security/AccessPolicy.cs` and in each set's
`README.md`. The loader refuses any path that contains `answer_key`.
