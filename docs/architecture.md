# Architecture

An AI layer **over** CAVT's existing sources. It reads, searches, cites and suggests.
It never changes the official repositories (DIWAN, shared folders), which stay the system of record.

```mermaid
flowchart TD
    UI["Next.js UI<br/>(Arabic/English, RTL)"] -->|JWT| API
    subgraph API["ASP.NET Core API (fullstack)"]
        AUTH[Auth + roles]
        ACL[Access policy<br/>Security/AccessPolicy.cs]
        SRCH[Hybrid search<br/>keyword + vector]
        APPR[Approval queue]
        AUD[Audit log]
    end
    API -->|question + user JWT| AI
    subgraph AI["Python AI service (AI team)"]
        AGENT[Agent: 3 answer levels]
        LLM["Local LLM qwen3.5:4b<br/>(Ollama on the host)"]
        EMB[Embeddings bge-m3]
        RR["Reranker bge-reranker-v2-m3<br/>(GPU only)"]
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
| `frontend` | Next.js UI (static export, served by nginx) | حلا |
| `db/init.sql` | Shared schema + Arabic normalization | Shared (changes need both sides to agree) |
| `ai-service/app` | FastAPI: agent, LLM wrapper, embeddings | AI team |
| `ai-service/ingest` | PDF/OCR/chunking/embedding loader | AI team |
| `data/sample` | Synthetic sample data | AI team + QA |
| `eval`, `loadtest` | Judged tests T1–T6, 3-user load test | Everyone |

## Key technical choices

- **One database (Postgres + pgvector)** for metadata, vectors, users, approvals and audit. Simple to run, back up and explain.
- **Hybrid retrieval**: Postgres full-text (`simple` config + `ar_normalize()`) + vector search, merged with Reciprocal Rank Fusion.
- **bge-m3 embeddings**: multilingual, so an Arabic question can find an English document and the reverse.
- **Local LLM behind one wrapper** (`ai-service/app/llm.py`): `qwen3.5:4b` on Ollama, on the same machine. No document text leaves it, no API key. An Ollama model that runs on Ollama's servers (name with `cloud`) is refused; hosted providers stay in the code as an option, off by default.

## Inside the AI service (حلا)

The AI only ever receives passages the user may read: the permission filter runs in the API's SQL first.

```mermaid
flowchart TD
    Q[Question] --> N["Normalise Arabic<br/>+ dialect to MSA words"]
    N --> S["/internal/search<br/>keyword + meaning, RRF"]
    S --> R{"GPU?"}
    R -->|yes| RR[Reranker]
    R -->|no| G
    RR --> G{"Relevance gate"}
    G -->|nothing close| NE["Same 'no evidence' answer<br/>(missing or forbidden look alike)"]
    G -->|"list asked"| L0["Level 0: list of documents / follow-ups"]
    G -->|"one sentence answers it"| L1["Level 1: exact quote + citation"]
    G -->|"explain / compare / summarise"| L2["Level 2: local LLM writes from 3 passages"]
    L2 --> GC["Grounding check:<br/>every [n] exists, every number is in the sources"]
    GC -->|fails or too slow| L1
    L2 --> SC{"LLM says no evidence?"}
    SC -->|yes| SEC["Second chance: question restated<br/>(MSA | English), searched again"]
    L1 --> F["Flags: conflict, superseded_source,<br/>low_ocr_confidence, uncertain_status"]
    GC --> F
```

| Step | File (`ai-service/app/`) | What it does |
|---|---|---|
| Normalise | `normalize.py`, `dialect.py`, `glossary.json` | hamza, ى/ي, ة/ه, digits, typos; Jordanian words (`قديش` → `كم`) added to the keyword search |
| Choose the level | `levels.py` | list, exact quote, or written answer; letterhead lines are never quoted |
| Write | `llm.py`, `agent.py` | Ollama, temperature 0.1, 3 passages of at most 600 characters, 60 s limit |
| Check | `grounding.py` | a written answer with a citation or number not in the sources gets `unverified_numbers` |
| Conflicts | `levels.py` | two current documents with different values for the same fact → `conflict`, both shown |
| Versions | `versions.py` | an answer from an old version or a draft → `superseded_source`; a draft is still answered from, and the answer starts by saying it is not approved yet |
| Time limit | `agent.py` | 80 s for the whole answer; past it, the best exact quote is returned |

**Reading documents** (`ai-service/ingest/`, ربا): Word, text PDF, tables, and scans with OCR (Tesseract `ara+eng`,
rotation fixed, image cleaned with OpenCV). Each passage keeps its page and its OCR confidence. Text is split by
paragraph, embedded with bge-m3 and stored in PostgreSQL + pgvector.
