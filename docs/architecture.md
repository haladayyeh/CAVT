# Architecture

An AI layer **over** CAVT's existing sources. It reads, searches, cites and suggests.
It never changes the official repositories (DIWAN, shared folders), which stay the system of record.

```mermaid
flowchart TD
    UI["React UI<br/>(Arabic/English, RTL)"] -->|JWT| API
    subgraph API["ASP.NET Core API (fullstack)"]
        AUTH[Auth + roles]
        ACL[Access policy<br/>Security/AccessPolicy.cs]
        SRCH[Hybrid search<br/>keyword + vector]
        APPR[Approval queue]
        AUD[Audit log]
    end
    API -->|question + user JWT| AI
    subgraph AI["Python AI service (AI team)"]
        AGENT[Agent + LLM]
        EMB[Embeddings bge-m3]
    end
    AI -->|"/internal/* tools<br/>(user JWT + internal key)"| API
    API --> DB[("PostgreSQL + pgvector")]
    ING["Ingestion<br/>PDF, OCR (Tesseract ara+eng), chunks, embeddings"] --> DB
    DIWAN[(DIWAN sample)] --> ING
    FOLD[(Shared folders + filing guide)] --> ING
```

## How one question flows

1. The user asks in the UI. The UI sends it to `POST /api/chat` with the user's JWT.
2. The API forwards the question **and the user's JWT** to the AI service (`POST /chat`).
3. The agent decides what it needs and calls the API's tools (`/internal/search`, `/versions`, `/followups`, `/actions`), passing the same JWT.
4. The API runs the search **with the permission filter inside the SQL**. Restricted chunks never leave the database.
5. The agent writes an answer from those chunks only, with citations and flags (no evidence, conflict, low OCR quality, superseded).
6. The API checks the citations again (defense in depth), writes the audit log, and returns the answer with its response time.

## Security model (slide 9)

| Rule | Where it is enforced |
|---|---|
| No restricted titles/snippets/content for unauthorized users | `AccessPolicy` in SQL (search) and LINQ (documents, versions, follow-ups). Restricted docs return 404, so even their existence is hidden. |
| No fabrication | Agent prompt: answer only from sources, else `no_evidence`. Checked by the eval set. |
| No autonomous changes | Agent can only call `POST /internal/actions`, which creates a *pending* action. No endpoint modifies source documents. |
| Explicit review | `POST /api/actions/{id}/approve|reject`, reviewer roles only, with override. |
| Auditability | Every login, chat, agent search, document open and review is written to `audit_log`. |
| AI service is not public | Not exposed in Docker. `/internal/*` requires `X-Internal-Key` **and** the user's JWT. |

## Components and owners

| Folder | What | Owner |
|---|---|---|
| `backend/Cavt.Api` | ASP.NET Core 10 API: auth, ACL, search, approvals, audit | Fullstack |
| `frontend` | React + Vite + Tailwind UI | Fullstack |
| `db/init.sql` | Shared schema + Arabic normalization | Shared (changes need both sides to agree) |
| `ai-service/app` | FastAPI: agent, LLM wrapper, embeddings | AI team |
| `ai-service/ingest` | PDF/OCR/chunking/embedding loader | AI team |
| `data/sample` | Synthetic sample data | AI team + QA |
| `eval`, `loadtest` | Judged tests T1–T6, 3-user load test | Everyone |

## Key technical choices

- **One database (Postgres + pgvector)** for metadata, vectors, users, approvals and audit. Simple to run, back up and explain.
- **Hybrid retrieval**: Postgres full-text (`simple` config + `ar_normalize()`) + vector search, merged with Reciprocal Rank Fusion.
- **bge-m3 embeddings**: multilingual, so an Arabic question can find an English document and the reverse.
- **LLM behind one wrapper** (`ai-service/app/llm.py`): hosted API for the hackathon, local model option in the roadmap.
