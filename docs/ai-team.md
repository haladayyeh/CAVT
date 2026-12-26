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

Every search returns *something* the user may read. The gate is only a cheap pre-filter; the local LLM is the judge.

| Best result | Answer |
|---|---|
| < 0.25 of the question's words **and** meaning similarity < 0.35 | uniform "no evidence" answer at once (same text whether the document is missing or forbidden) |
| ≥ 0.5 of the words in one sentence | that exact sentence (level 1, no LLM) |
| anything in between | the LLM reads the top 3 passages and answers, or replies NO_EVIDENCE, which becomes the same uniform answer; without an LLM, the list of closest documents |

Why the LLM decides: words and meaning alone cannot tell "related" from "answers it". Measured with
`ai-service/tools/calibrate.py`: a question that has an answer scored similarity 0.303, a forbidden one 0.308.
The floor was chosen on both question sets (interim users and the dataset's 8 users) so that every question that
has an answer reaches the LLM. This is safe because access control happens before: forbidden documents are
filtered in SQL and never reach the AI (`tests/security/check_access.py`: 1064/1064, 0 leaks).
Cost: more questions use the LLM (~20 to 30 s on CPU), hence the streaming request.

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

### Conflicts, and what we measured before choosing

Two checks, both without the LLM:
* **Same numbers, different documents** (`levels.detect_conflict`): sentences worded like the question give
  different numbers in two current documents (Q02: 3,000 vs 5,000 JOD).
* **A source that reports the disagreement** (`levels.detect_reported_conflict`): a current document names a
  discrepancy (توضيح / تعارض / discrepancy / clarify) and gives two values of the same duration or amount on the two
  sides of "بينما / whereas" (Q03: 6 months vs 12 months, the two sides in English and in Arabic).

Rejected after measuring (`tools/conflict_probe.py`): comparing quantities across documents by meaning (bge-m3).
A real conflict scored 0.69 while two different facts of one topic scored up to 0.81 (two bids, two thresholds), so no
threshold separates them; it raised the conflict flag on 9 questions that have none.

Also measured and not adopted (`tools/calibrate.py`, columns rank_by_sim / rank_blend): re-ranking the search results
by meaning. It moves some expected documents up (Q12 4 -> 1) and others down (Q02 3 -> 6, Q21 1 -> 5), and costs one
embedding per result on CPU.

Latest full results (26 Dec 2026, with the Q34 fix): **dummy 31/31, hard 33/34, 0 leaks** (64/65), check_access 1064/1064 and 1160/1160. Details and the miss: `docs/test-results.md`.

Earlier: `eval/questions_cavt.jsonl` (real users): 29/31, 0 leaks.

Held-out set (`CAVT_Hard_Set`: 145 other documents, long manuals, 3 new questions; final code, 2026-12-20): **27/34, 0 leaks**, the 3 new questions all pass; check_access 1160/1160. Misses: the answer document is crowded out by long manuals (Q07, Q09, Q12, Q15), a correct answer from another document than the key expects (Q06), and the conflict flag missing on Q02/Q03 (answers right).

Several users at once (`loadtest/run.py`, laptop CPU, no GPU, final settings, reranker off): 3 users for 120 s -> 31 answers, 0 errors, p50 3.1 s, p95 64 s; 8 users -> 109 answers, 0 errors, p50 5.1 s, p95 25 s, max 68 s. Under load the written answers are shared (cache) and limited (LLM_MAX_BUSY); the others get the exact quote at once. (With the light reranker on: 8 users -> 1 error of 69, p95 67 s.)

Reranker (second stage, `app/rerank.py`, BAAI/bge-reranker-v2-m3), measured with `tools/retrieval_probe.py` on the
real users (27 questions with an expected document; "first 3" = what the LLM reads):

| Order | First 3 | First 8 |
|---|---|---|
| search only (now) | 24 | 26 |
| one document takes at most 2 places | 24 | 26 |
| reranker | 26 | 26 |
| reranker + at most 2 per document | 26 | 27 |
| search and reranker fused | 25 | 27 |

Full eval with the reranker: 30/31 (Q12 fixed). Not adopted on CPU: 18 s per question (median, 20 passages, up to 44 s),
median answer 30 s, and the load test (3 and 8 users) ended with every request over the API's 90 s limit (504).
Then a light use (only the search's first 8, 256-token passages, skipped while the machine is busy): still 26/27 in the first 3, but +12 s per question (median) and eval 29/31, the same as without it. Off by default (`RERANKER=none`); worth turning on with a GPU. The per-document cap was rejected: it can push out the
answer when it is the third passage of the same manual.

### On a machine with a GPU (optional; results in `docs/test-results.md` once run)

Default: everything on the CPU (the measurements above). The same start command works on both kinds of machine and
picks the GPU only where there is an NVIDIA one (`nvidia-smi` answers), so a CPU machine is never affected:

```
powershell -ExecutionPolicy Bypass -File scripts\start.ps1 -Build
```

`scripts\gpu.ps1` (also used by `scripts\test_c.ps1`) adds `docker-compose.gpu.yml` for every `docker compose` command
of that window. If Docker cannot hand the GPU to a container, `start.ps1` starts on the CPU instead.
`$env:CAVT_GPU = "0"` forces the CPU on a GPU machine (to compare). By hand, the same as the script:

```
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d --build
```

`docker-compose.gpu.yml` only adds to the normal file: CUDA torch and the reranker in the AI image (`GPU=1`, first build
longer), the GPU given to the AI container, the reranker on (all 20 results, never skipped), 4 answers written at once.
Ollama on the host uses the GPU by itself. Check: `docker compose logs ai | findstr "reranker loaded"` must say `cuda`.
GPU memory: the LLM (~3-4 GB) and the reranker (~1-2 GB) share it, so 6 GB or more. Measure again on that machine.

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
