import os

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8080")
INTERNAL_KEY = os.getenv("INTERNAL_KEY", "dev-internal-key")
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://cavt:cavt@localhost:5432/cavt")  # ingestion only

EMBEDDINGS = os.getenv("EMBEDDINGS", "fake")          # fake | bge-m3
EMBED_DIM = 1024

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "none")      # none | ollama (local, recommended) | anthropic | openai
LLM_MODEL = os.getenv("LLM_MODEL", "")                # ollama: qwen3.5:4b (or qwen3.5:2b / gemma4:e4b)

# Local LLM (Ollama). From inside Docker Desktop the host is host.docker.internal.
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://host.docker.internal:11434")
# Below the API's 90 s limit for the AI service, so a slow LLM falls back to level 1 instead of an error.
LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT", "60"))

LOW_OCR_CONFIDENCE = float(os.getenv("LOW_OCR_CONFIDENCE", "0.6"))
