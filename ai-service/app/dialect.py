"""Understand Jordanian dialect before search: add MSA words next to dialect words.

Layer 1 (always, no model): dictionary in dialect.json.
Layer 2 (optional): the local LLM rewrites the question in MSA. Skipped if no LLM or if it is slow.
"""
import json
import re
from pathlib import Path

from .normalize import normalize

_DICT = {k: v for k, v in json.loads(Path(__file__).with_name("dialect.json").read_text(encoding="utf-8")).items()
         if not k.startswith("_") and v}


def expand(question: str) -> str:
    """Normalized question + MSA equivalents of dialect words. Never removes the user's own words."""
    q = normalize(question)
    extra = []
    for w in (re.sub(r"[؟?!.,،؛:]+$", "", w) for w in q.split()):     # "اغيب؟" is looked up as "اغيب"
        if w in _DICT:
            extra.append(_DICT[w])
        elif w.startswith("عال") and len(w) > 4:                            # عالمشتريات -> المشتريات
            extra.append(w[1:])
    return (q + " " + " ".join(extra)).strip()


REWRITE_PROMPT = (
    "Rewrite the user's question for a document search. Output ONE line: the question in Modern Standard Arabic, "
    "then ' | ', then the same question in English. Keep names, numbers and codes. No answer, no explanation.")


async def rewrite(question: str) -> str:
    """Layer 2: the local LLM restates the question in MSA and English (one line), or "" if no LLM / it fails.
    Measured only for now (tools/meaning_probe.py): it costs one LLM call before the search."""
    from . import llm
    if not llm.available():
        return ""
    try:
        text = await llm.complete(REWRITE_PROMPT, [{"role": "user", "content": question}])
    except Exception:
        return ""
    return " ".join((text or "").split())[:400]
