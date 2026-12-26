# CAVT AI Documentation Officer

A bilingual (Arabic / English) AI assistant over CAVT's documents: DIWAN correspondence and the shared departmental
folders. Staff and students ask in Jordanian dialect, MSA or English and get an answer **only from the documents they
are allowed to open**, with the source of every fact. It also shows the latest approved version of a procedure, flags
sources that contradict each other, lists letters still waiting for a reply, and suggests where a new file belongs.
It never changes an official document: every filing suggestion waits for a human reviewer.

Everything runs on one machine, **with no cloud AI**: the language model runs locally with Ollama.
Built for the CAVT × 42 Applied AI Innovation Challenge. All data in this repository is synthetic.

## Results at a glance

| Test | Result |
|---|---|
| Answer quality, 65 questions on 2 sets (one held out) | **64 / 65**, 0 leaks |
| Permission check, 8 users × every document | **2,224 / 2,224**, 0 leaks |
| 8 users at once, 3 to 4 minutes, laptop CPU | 106 of 107 answered (p95 47 s) |

Details: [`docs/test-results.md`](docs/test-results.md).

## How it works

![How a question becomes a cited answer](docs/screenshots/architecture.png)

Details: [`docs/architecture.md`](docs/architecture.md).

## What it looks like

| | |
|---|---|
| ![Two sources disagree: both are shown, with the conflict alert](docs/screenshots/07-conflict.png) | ![A student sees only Ask](docs/screenshots/03-student-ask.png) |
| Two current documents disagree on a limit: CAVT shows both, each with its source, and says so. | A student signs in and sees only Ask; answers come only from what students may open. |
| ![Manager overview](docs/screenshots/05-manager-overview.png) | ![Audit log in Arabic](docs/screenshots/10-audit-log-ar.png) |
| A manager's overview: only the documents this person can open are counted. | The admin's audit log, in Arabic: every sign-in, question and decision, with answer times. |

More screens: [`docs/design-system.md`](docs/design-system.md#screens).

## Run it

**You need:** Docker Desktop (Windows: WSL 2 engine), [Ollama](https://ollama.com), and Python 3 with `httpx` for the tests.
About 15 GB free disk (most of it for the models). A GPU is optional.

**1. The local language model**

```
ollama pull qwen3.5:4b
```

**2. Settings**: copy the example and set two random keys.

```
cp .env.example .env
```

Generate each key with `openssl rand -base64 48` (Linux, macOS) or, in PowerShell:

```
$b = New-Object byte[] 48; [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b); [Convert]::ToBase64String($b)
```

Put them in `.env` as `JWT_KEY` and `INTERNAL_KEY`. Never commit `.env` (it is in `.gitignore`).

**3. Start**: one command, on the GPU when the machine has an NVIDIA one, on the CPU otherwise.

```
powershell -ExecutionPolicy Bypass -File scripts\start.ps1 -Build      # Windows
bash scripts/start.sh --build                                          # Linux
```

The first build downloads the models and takes a while. Later starts: the same command without `-Build` / `--build`.

**4. Load the documents** (one set at a time)

```
docker compose exec ai python -m ingest.ingest data/cavt_dummy/documents.jsonl
```

For the hard set: `docker compose down -v`, start again, then load `data/cavt_hard/documents.jsonl`.

**5. Open** http://localhost:8081 on the same machine (the API listens on this machine only).

## Accounts

Password for every demo account: `demo123`. The prefix of the username says the role.

| Username | Role | Department | Pages |
|---|---|---|---|
| `st-omar` | Student | | Ask |
| `emp-sara` | Employee | HR | Ask, Add a file |
| `emp-laith` | Employee | Finance | Ask, Add a file |
| `emp-rana` | Employee | Training | Ask, Add a file |
| `emp-noor` | Employee | Programs | Ask, Add a file |
| `mgr-ahmad` | Manager | HR | + Overview, Approvals, Documents, Agreements, Follow-ups |
| `mgr-hala` | Manager | Procurement | + Overview, Approvals, Documents, Agreements, Follow-ups |
| `adm-dima` | Admin | | everything, + Users, Audit log |

What each person can open is decided by the API, in SQL, before any document reaches the AI
(`backend/Cavt.Api/Security/AccessPolicy.cs`): public for everyone, internal for all staff, confidential for the
owning department, restricted for its manager, drafts for the owning department only, unclassified for the admin only.

## On a GPU

`scripts/start.ps1` / `start.sh` add `docker-compose.gpu.yml` when `nvidia-smi` answers: the search models run on the
GPU and the reranker is turned on. `CAVT_GPU=0` forces the CPU. On a small card (4 GB) also set `GPU_HALF=1` and
`LLM_NUM_GPU=0` in `.env`. See [`docs/ai-team.md`](docs/ai-team.md).

## Tests

```
docker compose run --rm ai python -m pytest -q tests                  # AI unit tests (after: docker compose build ai)
powershell -ExecutionPolicy Bypass -File scripts\test_c.ps1            # full test, both sets (Linux: bash scripts/test_c.sh)
python eval/run_eval.py eval/questions_cavt.jsonl                      # answers, citations, leaks (one set)
python tests/security/check_access.py --internal-key <INTERNAL_KEY>    # every user x every document
python loadtest/run.py --users sara,ahmad,laith,hala,omar,dima,rana,noor --duration 180   # several users at once
```

`run_eval.py` exits with code 2 if any answer cites a document the user may not open.

## What is where

| Folder | What | Owner |
|---|---|---|
| `frontend/` | Next.js UI (Arabic / English, dark mode), served by nginx | Hala |
| `ai-service/app/` | AI service: search, answer levels, local LLM, grounding and conflict checks | Hala |
| `ai-service/ingest/` | Reading documents: Word, PDF, tables, OCR of scans, chunks, embeddings, filing rules | Rabaa |
| `backend/Cavt.Api/` | ASP.NET Core API: sign-in, permissions, search, approvals, users, audit log | Akram |
| `db/init.sql` | PostgreSQL + pgvector schema | Akram |
| `eval/`, `tests/security/`, `loadtest/` | Question sets and results, permission check, load test | all |
| `CAVT_Dummy_Dataset/`, `CAVT_Hard_Set/` | Synthetic source documents | |
| `data/` | The two sets converted for loading (`documents.jsonl`) | |
| `app/` | A small SQLite copy of the index, used only to measure reading and OCR quality (`eval/measure_reading.py`) | Rabaa |

The `_answer_key/` folders are read only by the tests. They are never loaded into the system, never mounted into the
AI container, and the loader refuses any path that contains `answer_key`.

## Documents

| | |
|---|---|
| [`docs/architecture.md`](docs/architecture.md) | How a question flows, the security model, the AI service inside |
| [`docs/test-results.md`](docs/test-results.md) | Test results, including restricted, contradictory and scanned documents |
| [`docs/capacity-cost.md`](docs/capacity-cost.md) | Models, hardware, measured speed, storage growth, monthly cost (electricity only), limits |
| [`docs/roadmap.md`](docs/roadmap.md) | The next 6 months |
| [`docs/demo-script.md`](docs/demo-script.md) | The live demo, step by step |
| [`docs/ai-team.md`](docs/ai-team.md) | AI design decisions and what we measured before each one |
| [`docs/reading_ocr_report.md`](docs/reading_ocr_report.md) | How well each kind of file is read |
| [`docs/design-system.md`](docs/design-system.md) | The UI: pages per role, alerts, look |
| [`docs/api-contract.md`](docs/api-contract.md), [`docs/data-format.md`](docs/data-format.md) | API and data formats |

## Team

Team lead: **Hala Dayyeh**.

Hala: AI search and answers, frontend · Rabaa: data and document reading · Akram: backend, database, Docker.
