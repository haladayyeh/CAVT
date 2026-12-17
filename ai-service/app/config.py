import os

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8080")
INTERNAL_KEY = os.getenv("INTERNAL_KEY", "dev-internal-key")
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://cavt:cavt@localhost:5432/cavt")  # ingestion only

EMBEDDINGS = os.getenv("EMBEDDINGS", "fake")          # fake | bge-m3
EMBED_DIM = 1024

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "none")      # none | anthropic | openai
LLM_MODEL = os.getenv("LLM_MODEL", "")

LOW_OCR_CONFIDENCE = float(os.getenv("LOW_OCR_CONFIDENCE", "0.6"))
