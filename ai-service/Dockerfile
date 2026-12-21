# Pinned: a new upstream python:3.12-slim would otherwise rebuild everything (torch + the 2.2 GB model) by surprise.
FROM python:3.12-slim@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-ara poppler-utils \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Real multilingual embeddings (EMBEDDINGS=bge-m3). CPU-only torch: no GPU libraries, much smaller image.
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir "sentence-transformers>=3.0"
# The model (~2.2 GB) is downloaded once at BUILD time and stored in the image,
# so the running system needs no internet (offline demo, no data leaves the machine).
ENV HF_HOME=/models HF_HUB_DISABLE_TELEMETRY=1
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('BAAI/bge-m3')"
# GPU machines only (docker-compose.gpu.yml sets GPU=1): CUDA torch and the reranker (app/rerank.py, ~2.2 GB).
# With the default GPU=0 both steps do nothing: the CPU image stays as it is, and so do the cached layers above.
ARG GPU=0
RUN if [ "$GPU" = "1" ]; then pip install --no-cache-dir --force-reinstall torch \
        --index-url https://download.pytorch.org/whl/cu124; fi
RUN if [ "$GPU" = "1" ]; then python -c "from sentence_transformers import CrossEncoder; \
        CrossEncoder('BAAI/bge-reranker-v2-m3')"; fi
ENV HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1

COPY . .
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
