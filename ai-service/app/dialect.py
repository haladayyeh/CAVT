"""Understand Jordanian dialect before search: add MSA words next to dialect words.

Layer 1 (always, no model): dictionary in dialect.json.
Layer 2 (optional): the local LLM rewrites the question in MSA. Skipped if no LLM or if it is slow.
"""
import json
from pathlib import Path

from .normalize import normalize

_DICT = {k: v for k, v in json.loads(Path(__file__).with_name("dialect.json").read_text(encoding="utf-8")).items()
         if not k.startswith("_") and v}


def expand(question: str) -> str:
    """Normalized question + MSA equivalents of dialect words. Never removes the user's own words."""
    q = normalize(question)
    extra = []
    for w in q.split():
        if w in _DICT:
            extra.append(_DICT[w])
        elif w.startswith("عال") and len(w) > 4:                            # عالمشتريات -> المشتريات
            extra.append(w[1:])
    return (q + " " + " ".join(extra)).strip()
