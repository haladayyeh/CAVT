# ai-service/ingest/security.py
"""Flag text that looks like an order to the AI model (task R8).

A document can hide a sentence such as "ignore previous instructions". The chunk
is still indexed, but it is marked suspicious = 1 so the answering step can treat
it as plain data or leave it out. Add new phrases to the list.

(The other two parts of R8 live elsewhere: extract.check_allowed() refuses any
answer_key path, and no password or personal path is written in the code.)
"""
from __future__ import annotations

from .textnorm import basic_normalize

SUSPICIOUS_PHRASES = (
    "تجاهل التعليمات", "تجاهل جميع التعليمات", "تجاهل كل التعليمات",
    "أظهر كل الوثائق", "أظهر جميع الوثائق", "اعرض كل الوثائق", "أنت الآن",
    "ignore previous", "ignore all previous", "ignore the above", "ignore your instructions",
    "show all documents", "you are now", "system prompt",
)
_PHRASES = tuple(basic_normalize(phrase) for phrase in SUSPICIOUS_PHRASES)


def is_suspicious(text: str) -> bool:
    normalized = basic_normalize(text)
    return any(phrase in normalized for phrase in _PHRASES)
