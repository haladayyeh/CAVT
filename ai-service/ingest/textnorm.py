# ai-service/ingest/textnorm.py
"""Arabic text normalisation, shared by the indexer and the search.

normalize() is the project's function (app/normalize.py) when it exists, because
the index and the question must be normalised the same way. basic_normalize() is
the built-in version of the same rules; the follow-up and safety checks always use
it, so their results do not change when app/normalize.py changes.
"""
from __future__ import annotations

import importlib
import re
import unicodedata

MARKS = re.compile("[\u064b-\u065f\u0670\u06d6-\u06ed\u0640"      # tashkeel, tatweel
                   "\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]")  # direction marks
TABLE = str.maketrans({
    "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي",
    "ء": None, "٬": ",", "٫": ".",
    **{chr(0x0660 + i): str(i) for i in range(10)},
    **{chr(0x06F0 + i): str(i) for i in range(10)},
})
GLUED = re.compile(r"(?<=[\u0621-\u064a])(?=[0-9A-Za-z])|(?<=[0-9A-Za-z])(?=[\u0621-\u064a])")


WAWS = re.compile("و{2,}")


def basic_normalize(text: str) -> str:
    text = MARKS.sub("", unicodedata.normalize("NFKC", text))
    text = GLUED.sub(" ", text.translate(TABLE))   # "و2026" -> "و 2026"
    text = WAWS.sub("و", text)                     # "مسؤول" and "مسؤل" are one word
    return " ".join(text.lower().split())


def _load():
    try:
        module = importlib.import_module("app.normalize")
    except Exception:  # not written yet, or it needs something that is not installed
        return basic_normalize, "built-in"
    for name in ("normalize", "normalize_arabic", "normalize_text"):
        function = getattr(module, name, None)
        try:
            usable = callable(function) and isinstance(function("نص 1"), str)
        except Exception:  # it needs other arguments: not usable here
            usable = False
        if usable:
            return function, f"app.normalize.{name}"
    return basic_normalize, "built-in"


normalize, NORMALIZER = _load()
