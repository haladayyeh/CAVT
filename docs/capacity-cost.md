# Technical capacity, sizing and cost

Everything runs on one machine, with no cloud AI and no paid API: no document text leaves the organisation.

## AI models and tools (AI)

| Part | What we use | Size | Licence | Runs on |
|---|---|---|---|---|
| Language model | `qwen3.5:4b` on Ollama | ~3 GB | Apache 2.0 | CPU, or the GPU by itself if there is one |
| Smaller model (weaker machines) | `qwen3.5:2b` | ~1.5 GB | Apache 2.0 | CPU |
| Embeddings (meaning search, Arabic ↔ English) | `BAAI/bge-m3` | ~2.3 GB | MIT | CPU or GPU |
| Reranker (second stage) | `BAAI/bge-reranker-v2-m3` | ~2.3 GB | Apache 2.0 | **GPU only** (too slow on CPU) |
| OCR | Tesseract (`ara` + `eng` + `osd`) | small | Apache 2.0 | CPU |
| PDF / Word reading | PyMuPDF, python-docx | small | AGPL-3.0 (PyMuPDF), MIT | CPU |
| Scan clean-up before OCR | OpenCV | small | Apache 2.0 | CPU |
| Fuzzy matching, Arabic normalisation | rapidfuzz, our own `normalize.py` | small | MIT | CPU |

PyMuPDF is AGPL: fine for this internal use; for a product sold to others it needs a commercial licence or a swap (e.g. pypdf).
`llm.py` refuses any Ollama model whose name contains `cloud`, so the model can never be sent off the machine by mistake.

## Measured on a CPU laptop (no GPU)

> Akram: please add CPU model, cores and RAM of the laptop.

| What | Result |
|---|---|
| Written answer (level 2) | 20 to 45 s (prompt reading is most of it) |
| Exact quote (level 1) and lists (level 0) | under a few seconds |
| Median per question, full test | 21 to 32 s |
| Full indexing of 145 documents (OCR included) | ~63 s |
| 8 users at once, 3 minutes | 219 answers, 0 errors, p50 1.9 s, p95 6.5 s (`loadtest/results.md`) |

Under load the system stays up: written answers are shared between users who ask the same thing (cache), the number of answers written at once is capped (`LLM_MAX_BUSY`), and the others get the exact quote at once instead of waiting.

## On a GPU machine

The same start command picks the GPU by itself when the machine has an NVIDIA one, and the CPU otherwise
(`scripts/start.ps1` on Windows, `scripts/start.sh` on Linux). With a GPU the reranker is turned on and 4 answers are written at once.
GPU memory needed: ~6 GB or more (the language model ~3-4 GB and the reranker ~1-2 GB share it).

> To be filled after the GPU run: GPU model, answer times, test results, load test.

| What | CPU laptop | GPU machine |
|---|---|---|
| Written answer | 20 to 45 s | |
| Median per question | 21 to 32 s | |
| Test pass (dummy + hard) | 64 / 65 | |
| 8 users, p95 | 6.5 s | |

## Infrastructure, storage, backup and monthly cost (Akram)

> To be written by Akram: RAM and CPU per container (`docker stats` under load), database size and growth per 1,000 documents,
> backup (`pg_dump`), and an approximate monthly server cost.

## Limits (AI)

- On CPU a written answer takes 20 to 45 s. A GPU brings this down a lot.
- Very poor scans are still read poorly (D125 ~20% of the words). These answers carry `low_ocr_confidence`.
- A rule buried deep in a long manual can be outranked by other passages (hard set Q07). The reranker on a GPU helps here.
- The model is small (4B) so it can run on a laptop. A bigger model on a server would write better summaries.
