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


_GLOSSARY = json.loads(Path(__file__).with_name("glossary.json").read_text(encoding="utf-8"))
_PREFIX = r"(?:و?(?:ال|بال|عال|لل|ب|ل))?"      # "الميكاترونكس", "بالميكاترونكس", "للمنح", "عالعطاء"


def _named(entries: dict, question: str) -> list[str]:
    """The glossary lines whose Arabic term is in the question, whatever its article or preposition."""
    q = f" {normalize(question)} "
    words = lambda term: (re.escape(re.sub(r"^ال", "", w)) for w in normalize(term).split())
    found = [t for t in entries if all(re.search(rf"\s{_PREFIX}{w}[\s؟?.,،!]", q) for w in words(t))]
    # "لجنة العطاءات" already says what "العطاءات" would
    return [f"{t} = {entries[t]}" for t in found if not any(t != o and t in o for o in found)]


def hints(question: str) -> str:
    """What the small LLM must know to restate THIS question, or "" (then its prompt is exactly the one measured
    before). It once turned "كم رسوم ساعة الميكاترونكس؟" into "What is the cost of the microtronics watch?", a
    workshop into a gym and "add and drop" into "withdrawal and deposit"."""
    programs, terms_ = _named(_GLOSSARY["programs"], question), _named(_GLOSSARY["terms"], question)
    text = ""
    if programs:
        text += (" The question is about a program of a technical training college: " + ", ".join(programs)
                 + ". \"ساعة\" of a program is a credit hour, never a watch.")
    if terms_:
        text += " Use these words in the English question: " + ", ".join(terms_) + "."
    return text


async def rewrite(question: str) -> str:
    """Layer 2: the local LLM restates the question in MSA and English (one line), or "" if no LLM / it fails.
    Measured only for now (tools/meaning_probe.py): it costs one LLM call before the search."""
    from . import llm
    if not llm.available():
        return ""
    try:
        text = await llm.complete(REWRITE_PROMPT + hints(question), [{"role": "user", "content": question}])
    except Exception:
        return ""
    return " ".join((text or "").split())[:400]
