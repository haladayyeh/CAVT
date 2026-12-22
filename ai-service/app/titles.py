"""Find documents by their TITLE or reference number, straight from the chat.

    "OUT/2026/0029"                 -> the letter with that reference
    "إجراء المشتريات"               -> every version of it the user may see (approved, draft, superseded)
    "بدي ملف سياسة الدوام والحضور" -> the request words are dropped, the title is looked up

The lookup is the Document Explorer's own endpoint (GET /api/documents?q=), called with the user's JWT: the API
applies the same access policy in SQL, so the list only ever holds documents this user may open, and the title
match uses the same Arabic normalization (ar_normalize: أ/إ/آ -> ا, ة -> ه ...).
Only short messages that are not questions are tried; when no title matches, the agent answers as before.
"""
import re

from .normalize import normalize

MAX_WORDS = 6            # a title, not a sentence
SHOWN = 10

_REF = re.compile(r"\b[A-Za-z]{2,5}/\d{4}/\d{1,6}\b")              # OUT/2026/0029, IN/2026/0051, MIN/2026/0015
_QUESTION = re.compile(r"(^|\s)(شو|ايش|إيش|شنو|قديش|كم|مين|ليش|لماذا|كيف|ايمتا|امتى|متى|هل|وين|اين|"
                       r"what|how|who|when|why|which|where|is|are|does|do|can)(\s|$)", re.IGNORECASE)
_ASK = re.compile(r"^((بدي|اريد|أريد|عطيني|اعطيني|افتح|افتحلي|جيبلي|ورجيني|show|find|open|get)\s+)+"
                  r"((ال)?(ملف|وثيقه|وثيقة|مستند)|the\s+|a\s+|document\s+|file\s+)*", re.IGNORECASE)


def title_query(message: str) -> str | None:
    """The title or reference to look up, or None when the message is a question or a sentence."""
    text = (message or "").strip()
    if ref := _REF.search(text):
        return ref.group(0).upper()
    text = re.sub(r"[؟?!.،,]+", " ", text).strip()
    # the request words are dropped, the title stays as typed (the API normalizes both sides in SQL)
    term = _ASK.sub("", text).strip()
    if not term or len(term) < 3 or len(term.split()) > MAX_WORDS or _QUESTION.search(normalize(term)):
        return None
    return term
