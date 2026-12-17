# Data format (ingestion input)

One JSON object per line in `data/**/documents.jsonl`. Columns match the `documents` table in `db/init.sql`.

| Field | Required | Values / notes |
|---|---|---|
| `id` | yes | UUID (stable, so citations and tests do not change) |
| `source` | yes | `diwan` or `folder` |
| `title` | yes | Arabic or English |
| `text` **or** `file` | yes | Inline text, or a PDF path relative to the jsonl (scanned pages are OCR'd) |
| `lang` | | `ar`, `en`, `mixed` |
| `external_ref` | | DIWAN number or original path |
| `department`, `folder_path`, `doc_type` | | Used for filing suggestions |
| `status` | | `approved`, `draft`, `superseded` (default `unknown`) |
| `version_group`, `version_label`, `supersedes_id` | | Same `version_group` = versions of one document |
| `doc_date`, `due_date` | | `YYYY-MM-DD` |
| `classification` | | `public` (everyone), `internal`, `restricted` |
| `allowed_roles` | | e.g. `["procurement","records_officer"]`. `admin` always has access. |
| `correspondent`, `direction`, `reply_status` | | DIWAN letters. `reply_status` empty = unknown, so the agent must flag it. |

Roles: `admin`, `records_officer`, `procurement`, `hr`, `training`, `staff`.
