"""Arabic/English text normalization for the agent (levels, grounding, dialect).

Same idea as ar_normalize() in db/init.sql, plus a few cases that one does not cover yet
(hamza on waw/ya, standalone hamza, doubled waw, digits or Latin glued to Arabic words).
Tested on the CAVT dummy data: see tests/test_normalize.py.
"""
import re
import unicodedata

_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٬", "01234567890123456789,")
_BIDI = re.compile("[\u200e\u200f\u202a-\u202e\u2066-\u2069]")
_MARKS = re.compile("[\u064b-\u065f\u0670\u0640]")          # tashkeel + tatweel
_DIGIT_LETTER = re.compile(r"(?<=\d)(?=[^\W\d])|(?<=[^\W\d])(?=\d)")
_LATIN_ARABIC = re.compile(r"(?<=[a-zA-Z])(?=[\u0621-\u064a])|(?<=[\u0621-\u064a])(?=[a-zA-Z])")


def normalize(text: str) -> str:
    t = unicodedata.normalize("NFKC", text or "")
    t = _BIDI.sub("", t)
    t = _MARKS.sub("", t)
    t = t.translate(_DIGITS)
    t = re.sub("[أإآٱ]", "ا", t).replace("ى", "ي").replace("ة", "ه")
    t = t.replace("ؤ", "و").replace("ئ", "ي").replace("ء", "")   # إجراء = اجرا
    t = re.sub("وو", "و", t)                                     # مسؤول = مسؤل
    t = _DIGIT_LETTER.sub(" ", t)                                # 45دينار -> 45 دينار
    t = _LATIN_ARABIC.sub(" ", t)                                # deadlineللتسليم -> deadline للتسليم
    return re.sub(r"\s+", " ", t).strip().lower()


def is_arabic(text: str) -> bool:
    letters = re.findall(r"[^\W\d_]", text or "")
    return bool(letters) and sum("\u0600" <= c <= "\u06ff" for c in letters) / len(letters) > 0.3
