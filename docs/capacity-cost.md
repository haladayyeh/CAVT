# Technical capacity, sizing and cost

Everything runs on one machine, with no cloud AI and no paid API: no document text leaves the organisation.

## What runs

| Container | What | Image | Port |
|---|---|---|---|
| `db` | PostgreSQL 17 + pgvector: documents, passages, vectors, users, approvals, audit log | `pgvector/pgvector:pg17` | 5432, this machine only |
| `api` | ASP.NET Core 10 API: sign-in, permissions, search, approvals, audit | built from `backend/` | 8080, this machine only |
| `ai` | Python AI service (FastAPI): answer levels, embeddings, reranker, OCR, loading | built from `ai-service/` | none (only the API reaches it) |
| `ui` | Next.js static site served by nginx | built from `frontend/` | 8081 |
| Ollama (on the host) | the local language model | Ollama | 11434 |

## AI models and tools

| Part | What we use | Size | Licence | Runs on |
|---|---|---|---|---|
| Language model | `qwen3.5:4b` on Ollama | ~3 GB | Apache 2.0 | CPU, or the GPU by itself if there is one |
| Smaller model (weaker machines) | `qwen3.5:2b` | ~1.5 GB | Apache 2.0 | CPU |
| Embeddings (meaning search, Arabic ↔ English) | `BAAI/bge-m3` | ~2.3 GB (~1.1 GB in half precision) | MIT | CPU or GPU |
| Reranker (second stage) | `BAAI/bge-reranker-v2-m3` | ~2.3 GB (~1.1 GB in half precision) | Apache 2.0 | **GPU only** (too slow on CPU) |
| OCR | Tesseract (`ara` + `eng` + `osd`) | small | Apache 2.0 | CPU |
| PDF / Word reading | PyMuPDF, python-docx | small | AGPL-3.0 (PyMuPDF), MIT | CPU |
| Scan clean-up before OCR | OpenCV | small | Apache 2.0 | CPU |
| Fuzzy matching, Arabic normalisation | rapidfuzz, our own `normalize.py` | small | MIT | CPU |

PyMuPDF is AGPL: fine for this internal use; for a product sold to others it needs a commercial licence or a swap (e.g. pypdf).
`llm.py` refuses any Ollama model whose name contains `cloud`, so the model can never be sent off the machine by mistake.

## Measured

| What | Laptop, CPU only | Linux, RTX 3050 4 GB (LLM on the CPU) |
|---|---|---|
| CPU, RAM | Intel Core i7-13620H (10 cores, 16 threads), 16 GB (Docker gets 7.6 GB) | Ryzen 7 6800H (8 cores), 14.9 GB |
| Test pass (dummy + hard) | **64 / 65** | 63 / 65 (before the Q34 fix) |
| Median per question | 26 s, 32 s | 4.5 s, 12.4 s |
| Written answer (level 2) | 20 to 45 s | 8 to 17 s |
| Exact quote, lists (levels 0 and 1) | under a few seconds | under 1 s |
| Several users | 8 users, current code: 107 answers, 1 error, p50 6.4 s, p95 47 s | 3 users: 47 answers, 0 errors, p95 56 s |
| Peak GPU memory | | 2.9 GB |
| Containers under load (8 users) | ai 231% CPU, 3.3 GB · db 169% CPU, 72 MB · api 36%, 166 MB · ui 12 MB | |

Full indexing of the 145 documents of the hard set (OCR included): about 25 minutes on the laptop CPU in the full
test; it gives 898 passages. New documents are added one by one when uploaded.

Under load the system stays up: written answers are shared between users who ask the same thing (cache), the number of
answers written at once is capped (`LLM_MAX_BUSY`: 2 on a CPU, 4 on a GPU), and the others get the exact quote at
once instead of waiting.

The same start command uses the GPU by itself when the machine has an NVIDIA one (`scripts/start.ps1`,
`scripts/start.sh`). With a GPU the reranker is on. GPU memory: 6 GB or more for everything on the GPU; on 4 GB set
`GPU_HALF=1` and `LLM_NUM_GPU=0` (search on the GPU, language model on the CPU).

## Storage

| What | Size |
|---|---|
| The models | ~7.6 GB (3 + 2.3 + 2.3) |
| Docker images | 11.5 GB (5 images, the AI image with bge-m3 the largest) |
| Database with the hard set (145 documents, 898 passages) | 22 MB (database and upload volumes: 80 MB) |
| Uploaded files | the `uploads` volume, 10 MB at most per file |

A passage stores its text, its page, its OCR confidence and one vector of 1,024 numbers.

**Growth** (estimated from the measured 22 MB for 145 documents and 898 passages): about 25 KB per passage, about
150 KB per document with its indexes.

| Documents | Database (estimate) |
|---|---|
| 1,000 | about 150 MB |
| 10,000 | about 1.5 GB |
| 100,000 | about 15 GB |

Files uploaded in the UI add their own size (10 MB at most each). The models do not grow. A backup (`pg_dump -Fc`)
is smaller than the database, because the indexes are rebuilt on restore.

## Sizing

| Size | Machine | What to expect |
|---|---|---|
| Pilot (one department) | one PC or laptop, 8 to 10 cores, 16 GB RAM, no GPU | measured: 8 users at once, 106 of 107 answered; written answers 20 to 45 s, p95 47 s |
| Institution | one server with an NVIDIA GPU of 8 GB or more, 32 GB RAM, SSD | reranker on and the language model on the GPU; measured only on a 4 GB card so far (search on the GPU: median 4.5 s and 12.4 s) |

More users than that has not been measured.

**Scale-up: what a larger system needs**

| Growth | Limit today | What it needs |
|---|---|---|
| More users at once | on a laptop CPU, 2 written answers at a time (`LLM_MAX_BUSY`); the others get the exact quote at once | a server with an NVIDIA GPU (8 GB or more): written answers in seconds, 4 at a time; past that, a second LLM machine behind the same AI service |
| More documents | none in the design: one HNSW vector index and one full-text index in PostgreSQL | disk per the growth table above; 32 GB RAM keeps a 100,000-document index in memory |
| First load of a large archive | about 25 minutes for the 145 documents of the hard set on the laptop CPU, mostly OCR of scans | a 10,000-document archive is about a day of loading on a laptop CPU (estimate), done once; after that only new or changed documents are loaded |
| Better answers | a 4B model, so it runs on a laptop | an 8B to 14B local model on the GPU server (roadmap month 3 to 4), still with no cloud |

## Portability

The whole system runs from one `docker compose` file on Windows (Docker Desktop with WSL 2) and on Linux, with the same
commands (`scripts/start.ps1`, `scripts/start.sh`). A GPU is optional and detected by itself. Nothing depends on a cloud
service: moving to another machine is a copy of the repository, `ollama pull qwen3.5:4b`, and a database restore
(`pg_restore`, below) or a fresh load of the documents. Tested on two machines: a Windows laptop (Intel i7, no GPU)
and a Linux laptop (AMD Ryzen 7, RTX 3050).

## Backup

The database holds everything the system adds (passages, vectors, approvals, audit log). The source documents stay
where they are (DIWAN, shared folders) and can be loaded again.

```
docker compose exec -T db pg_dump -U cavt -Fc cavt > cavt-backup.dump          # backup
docker compose exec -T db pg_restore -U cavt -d cavt --clean < cavt-backup.dump  # restore
```

Not automated yet: a nightly job is in the roadmap.

## Monthly cost

**The only running cost is electricity.** Nothing is bought or rented: the models are free, open-source and
downloaded once; there is no paid API, no per-question fee, no subscription and no licence fee.

| Item | Monthly | Why |
|---|---|---|
| Language model (`qwen3.5:4b`) | 0 JOD | open model (Apache 2.0), downloaded once, runs on the machine |
| Embeddings and reranker (bge-m3, bge-reranker-v2-m3) | 0 JOD | open models (MIT, Apache 2.0), downloaded once |
| AI API / cloud service | 0 JOD | none used: no document text leaves the machine |
| OCR (Tesseract) | 0 JOD | open source (Apache 2.0) |
| Software (PostgreSQL, pgvector, .NET, Python, Next.js, nginx, Docker Engine, Ollama) | 0 JOD | open source, no licence fee (on a Linux server Docker Engine is free; Docker Desktop on Windows is free for education and small organisations) |
| Hosting | 0 JOD | on a machine CAVT already has |
| **Electricity** | **about 5 to 13 JOD** | the only cost (estimate below) |

Electricity estimate: a PC or small server running all day at about 150 W on average uses about 108 kWh a month
(0.15 kW × 24 h × 30 days); at the business tariff of about 0.120 JOD per kWh that is **about 13 JOD a month**.
A laptop at about 60 W: about 43 kWh, **about 5 JOD a month**. These wattages are our assumption (not measured);
the tariff is from [GlobalPetrolPrices, Jordan](https://www.globalpetrolprices.com/Jordan/electricity_prices/)
(source: EMRC). Usage does not change the cost much: there is no fee per question.

Not a monthly cost: if CAVT wants written answers in seconds, a PC with an NVIDIA GPU of 8 GB or more is a one-time
purchase. The pilot runs without it (measured on a laptop CPU).

For comparison only (not recommended): a rented GPU server, e.g. Hetzner GEX44 (RTX 4000 Ada, 20 GB), costs
€232.30 a month + IPv4, excl. VAT, plus a one-time setup fee
([Hetzner's price list after its June 2026 adjustment](https://docs.hetzner.com/general/infrastructure-and-availability/price-adjustment/)).
It is in Germany: the documents would leave the country, which CAVT may not allow.

## Limits

- On a CPU a written answer takes 20 to 45 s. A GPU brings this down.
- Very poor scans are still read poorly (D125 ~20% of the words). These answers carry `low_ocr_confidence`.
- A rule buried deep in a long manual can be outranked by other passages (Q07 on the CPU). The reranker on a GPU fixes it.
- The model is small (4B) so it runs on a laptop. A bigger model on a server would write better summaries.
- Under 8 users at once on the laptop CPU, 1 of 107 questions got "AI service unavailable" (502) after 3 s; the user can ask again.
- One machine, no failover. The list of demo users is open without sign-in (for the demo); it goes away with SSO.
- The site is used from the machine that runs it (the API listens on this machine only).
- A scanned PDF uploaded in the UI is not read with OCR yet: it is marked as needing OCR, and the filing suggestion
  relies on its title (lower confidence). Scans loaded with the documents (`ingest`) are read with OCR.
