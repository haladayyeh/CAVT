"""Text -> 1024-dim vectors.

EMBEDDINGS=fake   : hashed bag-of-words, no download. Lets everyone run the stack on day 1.
EMBEDDINGS=bge-m3 : real multilingual model (Arabic <-> English). pip install -r requirements-ml.txt
"""
import hashlib
import math

from . import config

_model = None


def embed(texts: list[str]) -> list[list[float]]:
    if config.EMBEDDINGS == "bge-m3":
        global _model
        if _model is None:
            from sentence_transformers import SentenceTransformer
            _model = SentenceTransformer("BAAI/bge-m3", device=config.device(),
                                         model_kwargs=config.model_kwargs())
            _model.max_seq_length = 512   # our chunks are ~1000 characters; shorter limit = faster on CPU
        return _model.encode(texts, normalize_embeddings=True,
                             batch_size=8 if config.GPU_HALF else 32).tolist()
    return [_fake(t) for t in texts]


def _fake(text: str) -> list[float]:
    v = [0.0] * config.EMBED_DIM
    for word in text.lower().split():
        h = int(hashlib.md5(word.encode()).hexdigest(), 16)
        v[h % config.EMBED_DIM] += 1.0
    norm = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / norm for x in v]
