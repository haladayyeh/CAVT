# AI team (حلا + ربا)

Scope: `ai-service/` and `eval/`, plus `data/convert_cavt.py`. Backend, frontend, `db/` and docker are Akram's: we do not change them; we send him questions instead (end of this file).

## 1. Local, no cloud AI

The LLM runs on the same machine with **Ollama** (MIT licence, free). No document text leaves the machine, no API key.
CPU is enough (the organizers asked for low GPU use).

| Model | Size | Use |
|---|---|---|
| `qwen3.5:4b` | ~3 GB | default |
| `qwen3.5:2b` | ~1.5 GB | weaker laptops |
| `gemma4:e4b` | ~3 GB | alternative to compare |

All Apache 2.0. Never use an Ollama model whose name contains `cloud` (it runs on Ollama's servers): `llm.py` refuses it.

Setup on the host (Windows): install Ollama, then `ollama pull qwen3.5:4b`. In `.env`:

```
LLM_PROVIDER=ollama
LLM_MODEL=qwen3.5:4b
# OLLAMA_URL=http://host.docker.internal:11434   (default: the container reaches Ollama on the host)
```

`LLM_PROVIDER=none` still works: the system answers with levels 0 and 1 only.

## 2. Intelligence on demand: 3 answer levels

The permission filter is applied by the API **inside the SQL, before search**. The AI only ever sees documents the user may read.

| Level | When | How | LLM? |
|---|---|---|---|
| 0 | "show me the file…", "letters not replied to" | list of documents / follow-ups | no |
| 1 | one sentence answers it (coverage ≥ 50%) | the exact sentence «…» with its citation | no |
| 2 | explain / summarize / compare / "what did we agree" | local LLM writes from the sources, then `grounding.check` | yes |

If the LLM is down or too slow, level 2 falls back to level 1: the user always gets an answer.

Files (`ai-service/app/`):

- `normalize.py` Arabic normalization (hamza, ى/ي, ة/ه, tashkeel, tatweel, ٣→3, glued words).
- `dialect.py` + `dialect.json` Jordanian dialect → MSA words added to the keyword query (`قديش` → `كم`). The embedding uses the original question.
- `levels.py` chooses the level, finds the best sentence (rapidfuzz, tolerant to typos), detects conflicts (two current documents giving different numbers).
- `grounding.py` checks an LLM answer: every `[n]` must exist and every number must appear in the sources.
- `llm.py` Ollama call (`think: false`, temperature 0.1, `keep_alive` 30 min so the model stays loaded).
- `agent.py` the flow above.

### Relevance gate (no random answers)

Every search returns *something* the user may read, so the agent checks that it is actually about the question
(`levels.py`, measured on the 31 dummy-set questions):

| Best sentence covers | Answer |
|---|---|
| < 0.34 of the question's words (< 0.2 for explain / compare) **and** meaning similarity of the best result < 0.5 | uniform "no evidence" answer (same text whether the document is missing or forbidden) |
| < 0.34 of the words but similarity ≥ 0.5 (other language, other wording) | LLM answer, or the list of closest documents when there is no LLM |
| 0.34 to 0.5 | LLM answer, or the list of closest documents when there is no LLM |
| ≥ 0.5 | the exact sentence (level 1) |

Similarity = cosine(question, best result) with bge-m3, computed only when the words are not enough (one embedding).
Thresholds come from `ai-service/tools/calibrate.py` on the dummy set and were rounded, not fitted:
the highest "must say no evidence" question scored 0.474. Check them on the hard set before changing them.

Sentences repeated in two or more documents of the results (letterhead, "synthetic data" notice, signatures)
are never quoted. Flags (`superseded_source`, ...) describe the **cited** sources only.
The LLM gets the 3 best passages, each cut to its most relevant sentences (≤ 600 characters), at most 300 tokens out,
and a 60 s timeout (below the API's 90 s) so a slow model falls back to level 1 instead of an error.

### Flags added by the AI service

| Flag | Meaning |
|---|---|
| `uncertain_status` | a source has status `unknown`, or a follow-up whose reply status is unknown |
| `conflict` | two current sources give different numbers for the same question; both are shown |
| `unverified_numbers` | **new**: the LLM answer has a number or citation not found in the sources; a warning is added to the answer |

(`no_evidence`, `superseded_source`, `low_ocr_confidence` as in `docs/api-contract.md`.)

## 3. Who does what

**ربا: data and ingestion (`ai-service/ingest/`)**. The base of the project: if a document is read badly, nothing after it can answer well.
- DOCX support in `ingest.py` (79 of our 133 documents are Word).
- OCR quality: rotated / skewed / two-page scans (S01, S02, S03), `ocr_confidence`.
- Chunking by sentence / paragraph instead of fixed 1000 characters; tables (T01).
- Same normalization at indexing as at search (`app/normalize.py`).
- Follow-up detection from the letter text → `reply_status` pending / not_required, `due_date`.
- Filing suggestion for new uploads (documentation guide).

**حلا: search and answers (`ai-service/app/`, `eval/`)**.
- Levels, dialect, sentence extraction, conflicts, grounding, LLM prompt.
- `data/convert_cavt.py` (our dataset → `documents.jsonl`).
- `eval/run_eval.py` + question sets; measure speed per level.

Both: review each other's pull requests; run `pytest` and `run_eval.py` before every merge.

## 4. Our dataset in this system

```
python data/convert_cavt.py CAVT_Dummy_Dataset data/cavt_dummy --questions eval/questions_cavt.jsonl
python data/convert_cavt.py CAVT_Hard_Set      data/cavt_hard  --questions eval/questions_cavt_hard.jsonl
```

IDs are stable UUIDs (uuid5 of `D01`…), `id_map.csv` maps them back. `_answer_key/` is never ingested.
Word files are listed but are only readable after DOCX support lands in `ingest.py`.

Interim permission mapping (the API has no manager / student level yet):

| Our level | Here |
|---|---|
| 0 public | `public` |
| 1 internal | `internal`, all staff roles (draft: department role only) |
| 2 confidential | `restricted`, department role (`procurement` / `hr` / `training`) |
| 3 restricted (manager) | `restricted`, admin only (strictest until a manager level exists) |
| not classified yet | `internal`, admin only |

## 5. Tests

```
cd ai-service && pytest -q                 # unit tests, no Docker needed
python eval/run_eval.py eval/questions_cavt.jsonl
```

`run_eval.py` exits with code 2 if any forbidden document is cited (a leak). Results go to `eval/results.csv`.

## 6. Open questions for the backend (Akram)

1. Roles: organizers mention admin / manager / employee (maybe students). Can we add a manager flag (e.g. `is_manager` on users) so level-3 documents go to the department manager, and a `student` role that sees `public` only?
2. `internal` today = only `allowed_roles`. Is that intended, or should `internal` mean "every logged-in staff member"?
3. `ar_normalize()` in SQL: can it match `app/normalize.py` (hamza, ء, وو, digits)? Otherwise keyword search and the AI normalize differently.
4. Follow-ups endpoint returns incoming letters only; outgoing requests waiting for an answer are missed.
5. Minutes / circulars have no `direction`: fine as null?
