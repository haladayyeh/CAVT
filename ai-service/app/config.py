import os

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8080")
INTERNAL_KEY = os.getenv("INTERNAL_KEY", "dev-internal-key")
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://cavt:cavt@localhost:5432/cavt")  # ingestion only

EMBEDDINGS = os.getenv("EMBEDDINGS", "fake")          # fake | bge-m3
EMBED_DIM = 1024

# Second stage of the search (app/rerank.py): a cross-encoder reads the question WITH each passage and scores whether
# it answers. Measured on the laptop CPU (no GPU), on all 20 results: +2 questions with the answer in the first 3
# (24 -> 26 of 27), eval 29 -> 30 of 31, but 18 s per question and, with 3 users at once, every request over the API's
# 90 s limit. So the "light" use below: only the search's first RERANK_TOP results (the answer was in the first 8 for
# 26 of 27 questions), shorter passages, and skipped whenever the machine is already busy (then = the fast search).
# Measured light on the same laptop: still 26/27 in the first 3, but +12 s per question (median) and eval 29/31, the
# same as without it. So OFF on CPU; turn it on (RERANKER=bge-reranker-v2-m3) on a machine with a GPU.
RERANKER = os.getenv("RERANKER", "none")
RERANK_MODE = os.getenv("RERANK_MODE", "only")         # only (reranker order) | fuse (search + reranker, rerank.fuse)
RERANK_TOP = int(os.getenv("RERANK_TOP", "8"))          # results the reranker reads (the rest keep the search order)
RERANK_TOKENS = int(os.getenv("RERANK_TOKENS", "256"))  # per (question, passage) pair
# On a CPU the reranker steps aside while the machine is busy; on a GPU (docker-compose.gpu.yml) it always runs.
RERANK_SKIP_WHEN_BUSY = os.getenv("RERANK_SKIP_WHEN_BUSY", "1") == "1"


# Small GPU (4 GB): bge-m3 and the reranker in half precision, about 1.1 GB each instead of 2.3 GB. Ignored on a CPU.
GPU_HALF = os.getenv("GPU_HALF", "0") == "1"
# Layers of the LLM that Ollama puts on the GPU: empty = Ollama decides, 0 = none (leaves the card to the search).
LLM_NUM_GPU = os.getenv("LLM_NUM_GPU", "").strip()


def model_kwargs() -> dict:
    """Extra arguments for loading bge-m3 and the reranker."""
    if GPU_HALF and device() == "cuda":
        import torch
        return {"torch_dtype": torch.float16}
    return {}


def llm_gpu_options() -> dict:
    return {"num_gpu": int(LLM_NUM_GPU)} if LLM_NUM_GPU else {}


def device() -> str:
    """"cuda" when the image has CUDA torch and the container sees a GPU (docker-compose.gpu.yml), else "cpu"."""
    try:
        import torch
        return "cuda" if torch.cuda.is_available() else "cpu"
    except Exception:
        return "cpu"
# Results asked from the API (it filters permissions in SQL): 20 for the reranker to choose from, else 8, the order
# every measurement without the reranker was made with (the API's first 8 differ with a larger topK).
SEARCH_POOL = int(os.getenv("SEARCH_POOL", "20" if RERANKER not in ("", "none") else "8"))
SEARCH_KEEP = 8                                         # results the agent works with
# app/search.py: how much more the MEANING of the question counts than its keywords (1 = the API's equal mix).
MEANING_WEIGHT = float(os.getenv("MEANING_WEIGHT", "1"))
# Two eyes: the LLM reads the mix's first 3 + up to MEANING_SOURCES more passages found by meaning alone (0 = off).
MEANING_SOURCES = int(os.getenv("MEANING_SOURCES", "2"))
# A question that would end with "no information" is restated by the LLM (MSA + English) and searched once more.
SECOND_CHANCE = os.getenv("SECOND_CHANCE", "1") == "1"
# The bridge: the question restated in Arabic | English before the excerpts are cut, when the words cannot meet
# (agent._needs_bridge). One extra LLM call on those questions only. 0 = off.
BRIDGE = os.getenv("BRIDGE", "0") == "1"
# Second chance accepted only with a document the LLM had not read the first time (added before the prompt rule
# "never present one document as another", which now stops the stretched answers on its own). 0 = any answer.
NEW_EVIDENCE_ONLY = os.getenv("NEW_EVIDENCE_ONLY", "0") == "1"
# A short message that is a title or a reference number lists every matching document the user may open (titles.py).
TITLE_SEARCH = os.getenv("TITLE_SEARCH", "1") == "1"
# "Where should I file X?" is answered from the classification guide's rules; the guide is cited by its title.
FILING_GUIDE_TITLE = os.getenv("FILING_GUIDE_TITLE", "دليل تصنيف وحفظ الوثائق")
# A quote (level 1, no LLM) needs cosine(question, quoted sentence) >= this, else the LLM answers. 0 = off.
# Set from tools/quote_probe.py on both eval sets (good quotes vs wrong quotes), not guessed.
QUOTE_MIN_SIMILARITY = float(os.getenv("QUOTE_MIN_SIMILARITY", "0"))
ANSWER_DEADLINE = float(os.getenv("ANSWER_DEADLINE", "80"))    # seconds; the API gives this service 90
SECOND_CHANCE_MIN_SECONDS = 25                                  # less time left: no second chance
SECOND_CHANCE_MARGIN = 5     # seconds: a second chance that runs out of time ends before the answer's deadline
PER_DOCUMENT = 2             # only measured (tools/retrieval_probe.py), not used: a cap may push out the answer

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "none")      # none | ollama (local, recommended) | anthropic | openai
LLM_MODEL = os.getenv("LLM_MODEL", "")                # ollama: qwen3.5:4b (or qwen3.5:2b / gemma4:e4b)

# Local LLM (Ollama). From inside Docker Desktop the host is host.docker.internal.
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://host.docker.internal:11434")
# Below the API's 90 s limit for the AI service, so a slow LLM falls back to level 1 instead of an error.
LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT", "60"))

# Many users at once on a CPU (no large GPU): answers written by the LLM are shared and the queue is bounded.
LLM_MAX_BUSY = int(os.getenv("LLM_MAX_BUSY", "2"))        # LLM answers running or waiting; beyond: exact quote now
ANSWER_CACHE_SIZE = int(os.getenv("ANSWER_CACHE_SIZE", "500"))
ANSWER_CACHE_SECONDS = int(os.getenv("ANSWER_CACHE_SECONDS", "3600"))

LOW_OCR_CONFIDENCE = float(os.getenv("LOW_OCR_CONFIDENCE", "0.6"))
