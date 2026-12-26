# Architecture

An AI layer **over** CAVT's existing sources. It reads, searches, cites and suggests.
It never changes the official repositories (DIWAN, shared folders), which stay the system of record.

![How a question becomes a cited answer](screenshots/architecture.png)

The one-page view above; the detailed diagram and the parts follow.

```mermaid
flowchart TD
    UI["Next.js UI<br/>(Arabic/English, RTL)"] -->|JWT| API
    subgraph API["ASP.NET Core API (Akram)"]
        AUTH[Auth + roles]
        ACL[Access policy<br/>Security/AccessPolicy.cs]
        SRCH[Hybrid search<br/>keyword + vector]
        APPR[Approval queue]
        AUD[Audit log]
    end
    API -->|question + user JWT| AI
    subgraph AI["Python AI service (Hala, Rabaa)"]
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
3. The agent decides what it needs and calls the API's read tools (`/internal/search`, `/internal/documents/{id}/versions`, `/internal/followups`), passing the same JWT.
4. The API runs the search **with the permission filter inside the SQL**. Restricted chunks never leave the database.
5. The agent writes an answer from those chunks only, with citations and flags (no evidence, conflict, low OCR quality, superseded).
6. The API checks the citations again (defense in depth), writes the audit log, and returns the answer with its response time.

## Connectors and dependencies

- **Today (hackathon):** a file connector. Each repository sample (DIWAN, shared folders) comes as files plus a
  `manifest.csv` with its metadata (department, level, status, version, reference number). `data/convert_cavt.py` turns
  it into `documents.jsonl`, and `ingest` reads every Word or PDF file (OCR for scans) into PostgreSQL. A new source
  (the slide's "future source") is one more folder and manifest: nothing else changes.
- **In the UI:** "Add a file" adds a document to the `_PendingReview` area; it is filed only after a reviewer approves.
- **Later (roadmap months 2 to 3):** a read-only connector to the real DIWAN and shared folders, loading new and changed
  documents every night. The system never writes to them.
- **Dependencies:** Docker, Ollama with `qwen3.5:4b`, PostgreSQL 17 + pgvector, .NET 10, Python 3 (FastAPI, PyMuPDF,
  python-docx, Tesseract, OpenCV, sentence-transformers), Next.js and nginx. Versions, sizes and licences:
  `docs/capacity-cost.md`.

## Security model (slide 9)

| Rule | Where it is enforced |
|---|---|
| No restricted titles/snippets/content for unauthorized users | `AccessPolicy` in SQL (search) and LINQ (documents, versions, follow-ups). Restricted docs return 404, so even their existence is hidden. |
| No fabrication | Agent prompt: answer only from sources, else `no_evidence`. Checked by the eval set. |
| No autonomous changes | The AI service only reads (search, versions, follow-ups); it makes no write call. A filing suggestion is created by the API when a person uploads a file, as a *pending* action. No endpoint modifies source documents. |
| Explicit review | `POST /api/actions/{id}/approve|reject`, reviewer roles only, with override. |
| Auditability | Every login, chat, agent search, document open and review is written to `audit_log`. |
| AI service is not public | Not exposed in Docker. `/internal/*` requires `X-Internal-Key` **and** the user's JWT. |

## Components and owners

| Folder | What | Owner |
|---|---|---|
| `backend/Cavt.Api` | ASP.NET Core 10 API: auth, ACL, search, approvals, audit | Akram |
| `frontend` | Next.js UI (static export, served by nginx) | Hala |
| `db/init.sql` | Schema + Arabic normalization in SQL | Akram |
| `ai-service/app` | FastAPI: agent, answer levels, LLM wrapper, embeddings | Hala |
| `ai-service/ingest` | Word/PDF/OCR/chunking/embedding loader | Rabaa |
| `data/` | The two sets converted for loading (`data/convert_cavt.py`) | Hala |
| `eval`, `loadtest` | Judged tests T1–T6, 3-user load test | Everyone |

## Key technical choices

- **One database (Postgres + pgvector)** for metadata, vectors, users, approvals and audit. Simple to run, back up and explain.
- **Hybrid retrieval**: Postgres full-text (`simple` config + `ar_normalize()`) + vector search, merged with Reciprocal Rank Fusion.
- **bge-m3 embeddings**: multilingual, so an Arabic question can find an English document and the reverse.
- **Local LLM behind one wrapper** (`ai-service/app/llm.py`): `qwen3.5:4b` on Ollama, on the same machine. No document text leaves it, no API key. An Ollama model that runs on Ollama's servers (name with `cloud`) is refused; hosted providers stay in the code as an option, off by default.

## Inside the AI service (Hala)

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
    G -->|"explain / compare / summarise"| L2["Level 2: local LLM writes from up to 5 passages"]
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
| Write | `llm.py`, `agent.py` | Ollama, temperature 0 with a fixed seed (the same question on the same sources gets the same answer); up to 5 passages (the best 3 by search + 2 found by meaning alone), each at most 450 characters; at most 250 tokens out; 60 s limit |
| Check | `grounding.py` | a written answer with a citation or number not in the sources gets `unverified_numbers` |
| Conflicts | `levels.py` | two current documents with different values for the same fact → `conflict`, both shown |
| Versions | `versions.py` | an answer from an old version or a draft → `superseded_source`; a draft is still answered from, and the answer starts by saying it is not approved yet |
| Time limit | `agent.py` | 80 s for the whole answer; past it, the best exact quote is returned |

**Reading documents** (`ai-service/ingest/`, Rabaa): Word, text PDF, tables, and scans with OCR (Tesseract `ara+eng`,
rotation fixed, image cleaned with OpenCV). Each passage keeps its page and its OCR confidence. Text is split by
paragraph, embedded with bge-m3 and stored in PostgreSQL + pgvector.

## Inside the API (Akram)

| Part | How | Where |
|---|---|---|
| Sign-in | Username + password, hashed with ASP.NET Core `PasswordHasher` (PBKDF2). A JWT valid 8 hours carries the role and department | `AuthController`, `Security/JwtService.cs` |
| Brute force | 10 sign-ins a minute per client address; 30 questions or uploads a minute per user (protects the local LLM). Over the limit: 429 | `Program.cs` (rate limiter) |
| Who can open what | One rule, written once as a database query and used by search, documents, versions, follow-ups and agreements | `Security/AccessPolicy.cs` |
| Hidden existence | A forbidden document and a missing one get the same empty 404 (no trace id in the body) | `Program.cs`, `DocumentsController` |
| Roles | `Admin` and `Audit` controllers: admin only. Upload: not for students (403). Approve or reject: only a reviewer of the target department | `[Authorize(Roles = "admin")]`, `FilingController` (upload), `ActionsController` (approve, reject) with `AccessPolicy.CanReview` |
| Defense in depth | After the AI answers, every cited document is checked again against the user's access; any that fails is dropped and the answer says so (`citation_removed_by_access_policy`) | `ChatController` |
| AI service calls | `/internal/*` needs `X-Internal-Key` **and** the user's JWT, otherwise 404. The AI service has no port open to the network. 90 s limit per question (the AI stops at 80 s) | `Security/InternalOnlyAttribute.cs`, `docker-compose.yml` |
| Audit log | Every sign-in (and failed sign-in), question (with its citations, flags and response time), document opened, search by the AI, upload, approval, rejection, and user change | `Services/AuditService.cs`, table `audit_log` |
| Headers and errors | `nosniff`, `no-referrer`, `X-Frame-Options: DENY`; outside Development a plain 500 with no stack trace | `Program.cs` |

**Database** (`db/init.sql`, PostgreSQL 17 + pgvector): `users`, `documents` (metadata, classification, status,
version group), `chunks` (passage text, page, OCR confidence, full-text vector, 1024-dimension embedding),
`pending_actions` (filing suggestions waiting for review) and `audit_log`. Indexes: GIN on the full-text vector, HNSW on
the embedding (cosine), and one on (classification level, department) for the access filter.

**Ports**: the database (5432) and the API (8080) listen on this machine only (`127.0.0.1`); the UI (8081) is the only
port open to the network, and the browser reaches the API on `localhost`, so the system is used from the machine that runs it.
