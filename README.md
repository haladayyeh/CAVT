# CAVT AI Documentation Officer

A bilingual (Arabic / English) AI layer over CAVT's existing repositories, DIWAN correspondence and the shared
departmental folders. It searches, answers with citations, shows document status and versions, suggests where
to file new documents, and lists correspondence that needs follow-up. It never changes the official sources:
every simulated write waits for a human reviewer. Built for the CAVT x 42 Applied AI Innovation Challenge.
All data in this repository is synthetic.

## Run it

```
cp .env.example .env        # then set JWT_KEY and INTERNAL_KEY (openssl rand -base64 48)
docker compose up --build   # UI http://localhost:8081 · API http://localhost:8080 (OpenAPI: /openapi/v1.json)
python data/convert_cavt.py CAVT_Dummy_Dataset data/cavt_dummy
docker compose exec ai python -m ingest.ingest data/cavt_dummy/documents.jsonl
```

Sign in as one of the 8 dataset users (password `demo123`): sara (HR employee), ahmad (HR manager),
laith (Finance employee), hala (Procurement manager), omar (student), dima (admin), rana (Training employee),
noor (Programs employee). The LLM runs locally with Ollama (`docs/ai-team.md`); without it, answers use
the extractive levels only. After a schema change, reset the database once with `docker compose down -v`.

## What is where

| Folder | What |
|---|---|
| `frontend/` | React + Vite UI: overview, assistant, document explorer, agreements, follow-ups, filing, approvals, audit, administration |
| `backend/Cavt.Api/` | ASP.NET Core 10 API: auth, access policy, hybrid search, partners, filing, approvals, users, audit |
| `ai-service/` | Python AI service: agent, local LLM, grounding, ingestion and OCR |
| `db/init.sql` | PostgreSQL + pgvector schema |
| `CAVT_Dummy_Dataset/`, `CAVT_Hard_Set/` | Synthetic test data with answer keys (never ingested) |
| `docs/` | Architecture, API contract, data format, AI team notes |

## Tests

```
python tests/security/check_access.py --internal-key <INTERNAL_KEY>   # T3: every user x every document, explorer, agreements
python eval/run_eval.py eval/questions_cavt.jsonl                      # T1, T2: answers, citations, leaks
python loadtest/run.py                                                 # T6: 3 concurrent users
cd ai-service && pytest -q                                             # AI unit tests
```

Access rules (from the dataset): level 0 public, 1 all staff, 2 owning department, 3 owning department's
manager, drafts owning department only, unclassified documents admin only. They are enforced in SQL before
any document reaches the AI, in `backend/Cavt.Api/Security/AccessPolicy.cs`.
