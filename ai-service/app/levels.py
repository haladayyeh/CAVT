"""Intelligence on demand": every question gets the lightest answer level that is enough.

Level 0  search + rules : list of documents (with page and snippet), follow-ups.        No LLM.
Level 1  extractive     : the exact sentence from the best document, with its citation. No LLM.
Level 2  written answer : the local LLM writes an answer from the top passages.         LLM on CPU.

Most questions end at level 0 or 1, so the system stays fast and needs no GPU.
"""
import re

from rapidfuzz import fuzz

from .dialect import expand
from .normalize import normalize

# Words that carry no topic: never counted in a sentence's coverage and never sent to the keyword search (with
# "how" or "is" in the query, the OR search matched almost every English passage and long manuals won).
STOP = set("شو ما ماذا هو هي هم هن انا انت انتي احنا نحن هاد هاي هذا هذه ذلك تلك هناك هنا في من على علي عن الى "
           "الي اللي التي الذي الذين بدي بدنا اريد نريد قديش كم كيف وين اين ايمتا امتى متي هل او و ال لا مش مو "
           "بس كمان ايضا شي اشي عشان لانو لان اذا ازا لو مع عند لما ليش لماذا مين ايش اي كل كله كلها يعني طيب "
           "the a an of to in on at by for from with about as is are was were be been being am what which who whom "
           "how when where why do does did please i me my we our you your he she it its they them their this that "
           "these those there here can could should would will shall may might must have has had many much any some "
           "all very just and or not no so if than then also".split())

_FOLLOWUP = re.compile(r"(ما انرد|ما حدا رد|لسا ما|بدها متابعه|بدو متابعه|متابع|معلق|pending|follow ?up|no reply|unanswered)")
# "Where should I file this training report?" asks for a filing place (use case 03), not for a document
_FILING = re.compile(r"(وين|اين|فين)\s+((لازم|بدي|بقدر|ممكن|يجب|المفروض|بدنا)\s+)?(احط|احفظ|ارفع|اصنف|اخزن|نحط|نحفظ|نرفع|نصنف)"
                     r"|\bwhere\b.*\b(should|do|can|to)\b.*\b(file|put|save|store)\b|\bwhere\b.*\bfiled\b", re.IGNORECASE)
# A question that asks for an amount: a quote from ONE document is not enough when another says another number
_NUMBER_ASK = re.compile(r"(^|\s)(قديش|كم|بقديش|how many|how much)(\s|$)", re.IGNORECASE)


# "كم ساعة" / "قديش رسوم" / "how many hours": the thing counted. A quote that never names it is not the answer
# ("كم ساعة معتمدة ببرنامج الأمن السيبراني؟" quoted a letter about that program with 30 trainees and no hours).
_COUNTED_UNITS = ("يوم", "ايام", "ساعه", "ساعات", "دقيقه", "دقائق", "اسبوع", "اسابيع", "شهر", "اشهر", "سنه", "سنوات",
          "دينار", "رسوم", "راتب", "نسبه", "مره", "مرات", "متدرب", "موظف", "طالب",
          "day", "days", "hour", "hours", "minute", "minutes", "week", "weeks", "month", "months", "year",
          "years", "fee", "fees", "jod", "percent", "times", "trainees", "students", "employees")
_COUNTED = re.compile(r"(?:^|\s)(?:قديش|كم|بقديش|how many|how much)\s+(\S+)", re.IGNORECASE)


def unit_missing(question: str, sentence: str) -> bool:
    m = _COUNTED.search(normalize(question))
    if not m:
        return False
    unit = _TRAILING_PUNCT.sub("", m.group(1))
    if not any(_match(u, unit) for u in _COUNTED_UNITS):
        return False                       # "قديش بقدر ..." asks no unit
    return not any(_match(unit, w) for w in re.findall(r"[^\W\d_]+", normalize(sentence)))   # "الساعات:" -> "الساعات"


# A question in the middle of a conversation may lean on what came before ("وكم مدته؟", "how much is it?"). These
# words ask ABOUT a subject without naming one; a question made only of them is a follow-up.
_ASKED_ABOUT = _COUNTED_UNITS + (
    "مده", "سعر", "اسعار", "تكلفه", "كلفه", "بكلف", "مبلغ", "قيمه", "عدد", "رقم", "تاريخ", "موعد", "مواعيد", "وقت",
    "شروط", "شرط", "تفاصيل", "معلومات", "سبب", "مصدر", "صفحه", "نفس", "غير", "كمان", "اكثر", "اكتر", "اقل", "بالنسبه", "مثال",
    "اشرح", "وضح", "لخص", "ترجم", "عربي", "انجليزي", "per", "price", "cost", "duration", "long", "date", "deadline", "conditions", "details",
    "more", "less", "same", "other", "else", "about", "explain", "summarize", "translate", "example", "reason", "source", "page", "arabic", "english")
_POINTS_BACK = re.compile(r"(^|\s)[وفبل]?(هذا|هذه|هاد|هاي|هاذا|هيك|ذلك|تلك|هدول|هذول|فيه|فيها|منه|منها|عنه|عنها|عليه|عليها|اله|الها|"
                          r"it|its|that|this|these|those|they|them|their|he|his|she|her)(\s|$)", re.IGNORECASE)


def stands_alone(question: str) -> bool:
    """The question can be understood without the conversation before it: it names its own subject ("كم رسوم ساعة
    الميكاترونكس؟") and points at nothing said earlier. When unsure the answer is no."""
    words = [_TRAILING_PUNCT.sub("", w) for w in normalize(question).split()]
    if _POINTS_BACK.search(" ".join(words)):
        return False
    topic = [w for w in words if len(w) > 1 and w not in STOP and w.removeprefix("و") not in STOP]
    # "رسومه" and "مدتها" are "رسوم" and "مده" of something said earlier
    bare = lambda w: re.sub(r"(?<=\w{3})(ها|هم)$", "", re.sub(r"(ته|تها|تهم)$", "ه", w))
    named = [w for w in topic if not any(_match(a, v) for a in _ASKED_ABOUT 
                                       for x in (w, w.removeprefix("و")) for v in (x, bare(x), x.removesuffix("ه")))]
    return len(topic) >= 2 and len(named) >= 1


def is_filing_question(question: str) -> bool:
    return bool(_FILING.search(normalize(question)))


def numbers_disagree(question: str, hits: list[dict], skip: set[str] | None = None) -> bool:
    """For an amount question: two current passages among the results whose best sentence about the question
    holds different numbers. They can be two documents, or two articles of the SAME document (the hard set's
    regulation gives the annual leave as 21 days in article 73 and as "14 days with a medical report" in article
    82). Then the LLM reads both instead of one sentence being quoted. Article numbers are not amounts."""
    if not _NUMBER_ASK.search(normalize(question)):
        return False
    q = terms(question)
    skip = boilerplate(hits) if skip is None else skip
    found: list[set[str]] = []
    for h in hits:
        if h.get("status") in ("superseded", "draft"):
            continue
        best = max(((_coverage(q, s), s) for s in candidate_sentences(h, skip)), default=(0.0, ""))
        if best[0] >= MIN_COVERAGE and (nums := _numbers(_ARTICLE_REF.sub(" ", normalize(best[1])))):
            found.append(nums)
    values = found
    return any(a.isdisjoint(b) for i, a in enumerate(values) for b in values[i + 1:])


_FILE_ASK = re.compile(r"^(بدي|اريد|وين|اين|find|show|open)\b.*\b(ال)?(ملف|كتاب|وثيقه|نموذج|دليل|تقرير|document|file|letter|form)")
_EXPLAIN = re.compile(r"(اشرح|لخص|قارن|ليش|لماذا|اتفقنا|اتفاق|ملخص|الفرق|explain|summar|compare|why|agreed|difference)")
_NUM = re.compile(r"\d[\d,]*\d|\d")
_ARTICLE_REF = re.compile(r"(الماده|البند|بند|الفصل|article|section|clause)\s*\d+", re.IGNORECASE)   # "المادة 82"
_YEAR = re.compile(r"^(19|20)\d\d$")

# Relevance gate (docs/ai-team.md "Relevance gate"). It is only a cheap PRE-FILTER for clearly unrelated results:
# when something might be relevant, the local LLM reads the passages and answers NO_EVIDENCE if they do not answer.
# Access control does not depend on it: forbidden documents never reach the AI (filtered in SQL).
# Words and meaning alone cannot separate "related" from "answers it" (measured: a question with an answer scored
# 0.303, a forbidden one 0.308), so the floor is low and set on BOTH question sets, old and current users.
MIN_COVERAGE = 0.25          # share of the question's words in the best sentence
MIN_SIMILARITY = 0.35        # cosine(question, best result) with bge-m3
CLEAR_COVERAGE = 0.5         # one sentence is enough (level 1, no LLM)
MIN_SENTENCE_WORDS = 3
# A "sentence" longer than this is not one: a letter or circular with no full stops came out whole (letterhead,
# date, number, subject...) and was quoted because it held one word of the question. Such text is never QUOTED
# (best_sentences); the LLM still reads it (candidate_sentences, excerpts).
MAX_QUOTE_WORDS = 60


_TRAILING_PUNCT = re.compile(r"[؟?!.,،؛:]+$")


def terms(question: str) -> list[str]:
    words = (_TRAILING_PUNCT.sub("", w) for w in expand(question).split())   # "الصباحي؟" -> "الصباحي"
    return [w for w in words if w not in STOP and len(w) > 1]


def keywords(question: str) -> str:
    """What the keyword search gets: the topic words only (+ the dialect dictionary's MSA words). Falls back to
    the whole question when nothing is left (a question made only of common words)."""
    return " ".join(dict.fromkeys(terms(question))) or expand(question)


# The reader (ingest/chunk.py) starts every passage with "[title | department | status | version | date]".
# That line is metadata, not content: it never answers a question, so it is never quoted or compared.
_CHUNK_HEADER = re.compile(r"^\s*\[[^\]\n]*\|[^\]\n]*\]\s*")
# A passage deep in a long section repeats the section heading on its next line ("§ المادة 73: الإجازات").
# It helps search find the passage, but it is a title, not an answer, so it is never quoted either.
_SECTION_LINE = re.compile(r"^\s*§[^\n]*(\n|$)")


_LINE_END = re.compile(r"[.!؟?:؛;]\s*$")
_LINE_START_NEW = re.compile(r"^\s*([-•*▪◦]|\(?\d{1,3}[.)\-]|\(?[أ-ي][.)]\s|§|المادة|الماده|الفصل|الباب|"
                             r"article|section|chapter)", re.IGNORECASE)
WRAP_MIN_WORDS = 6           # a line wrapped by the PDF is long; a list item or a title line is usually short
# A letter's field line ("إلى: جميع الموظفين", "الموضوع: ...", "Ref: OUT/2026/0029") or a letterhead line with a
# label: never joined to or from. Joined, a circular came out as one "sentence" from its letterhead to its first
# real sentence, so the letterhead was no longer recognised as boilerplate and the fields were quoted.
_FIELD_LINE = re.compile(r"^\s*[^\s:]+(\s+[^\s:]+){0,2}\s*:")
FIELD_MAX_WORDS = 10         # "Article 70: Students arriving late ..." is a long sentence, not a field


def _is_field(line: str) -> bool:
    return bool(_FIELD_LINE.match(line)) and len(line.split()) <= FIELD_MAX_WORDS


def join_wrapped_lines(text: str) -> str:
    """PDF text keeps the printed line breaks, so a long sentence came out in two pieces ("... unless a" /
    "specific decision ..."). A line is joined to the next when it does not end a sentence, is long enough to be
    a wrapped line, and the next line does not start something new (list item, article, heading). Table rows
    ("Col: Val | Col: Val") are never joined."""
    lines = (text or "").split("\n")
    out: list[str] = []
    for line in lines:
        prev = out[-1] if out else ""
        if (prev.strip() and line.strip() and not _LINE_END.search(prev) and len(prev.split()) >= WRAP_MIN_WORDS
                and not _LINE_START_NEW.match(line) and " | " not in prev and " | " not in line
                and not _is_field(prev) and not _is_field(line)):
            out[-1] = prev.rstrip() + " " + line.lstrip()
        else:
            out.append(line)
    return "\n".join(out)


def split_sentences(text: str) -> list[str]:
    text = join_wrapped_lines(_SECTION_LINE.sub("", _CHUNK_HEADER.sub("", text or "")))
    return [s.strip() for s in re.split(r"(?<=[.!؟?])\s+|\n+", text) if len(s.strip()) > 15]


# Light Arabic stemming: dialect and MSA differ more in their prefixes and endings than in the root
# ("تاخرت" / "بتأخير", "عالدوام" / "الدوام", "مسموحلي" / "مسموح"). Two words also match when their stems do.
_PREFIXES = ("وبال", "وال", "بال", "فال", "كال", "لل", "عال", "ال", "و", "ف", "ب", "ل", "ع")
_SUFFIXES = ("تها", "تهم", "هما", "كما", "ات", "ون", "ين", "ها", "هم", "كم", "نا", "ني", "لي", "تي", "ت", "ه", "ي", "ك")
STEM_MIN = 3                 # a stem shorter than this is not compared (too many words would match)


def stem(word: str) -> str:
    w = word
    for p in _PREFIXES:
        if w.startswith(p) and len(w) - len(p) >= STEM_MIN:
            w = w[len(p):]
            break
    for s in _SUFFIXES:
        if w.endswith(s) and len(w) - len(s) >= STEM_MIN:
            w = w[:-len(s)]
            break
    return w


def _match(term: str, word: str) -> bool:
    if fuzz.ratio(term, word) >= 80:
        return True
    a, b = stem(term), stem(word)
    return (len(a) >= STEM_MIN and len(b) >= STEM_MIN and abs(len(a) - len(b)) <= 1   # "تلف" is no "تلفزي"
            and fuzz.ratio(a, b) >= 85)


def _coverage(q_terms: list[str], sentence: str) -> float:
    words = normalize(sentence).split()
    if not q_terms or not words:
        return 0.0
    hits = sum(any(_match(w, x) for x in words) for w in q_terms)
    return hits / len(q_terms)


def boilerplate(hits: list[dict]) -> set[str]:
    """Sentences repeated in two or more different documents of the results (letterhead, "synthetic data" notice,
    signature lines...). They never answer a question, so they are never shown as an answer."""
    seen: dict[str, set[str]] = {}
    for h in hits:
        for s in split_sentences(h.get("text", "")):
            seen.setdefault(normalize(s), set()).add(h.get("documentId"))
    return {s for s, docs in seen.items() if len(docs) > 1}


_SUBJECT_LINE = re.compile(r"^(الموضوع|subject)\s*:", re.IGNORECASE)   # a letter's subject repeats its title


def _is_title_line(sentence: str, title: str) -> bool:
    """The document's own title on its cover page ("سياسة الدوام والحضور"). A question that names the document
    shares all its words with that line, so it won the quote and the answer was the title alone. A title never
    answers; the LLM still reads the passage (excerpts take every sentence)."""
    t = _TRAILING_PUNCT.sub("", normalize(title or "")).strip()
    if not t:
        return False
    rest = _TRAILING_PUNCT.sub("", normalize(sentence)).replace(t, " ").split()
    return t in normalize(sentence) and len(rest) < MIN_SENTENCE_WORDS


# A letterhead or cover page read as a grid ("Sender: Partner X | Type: Incoming letter", "رقم الوثيقة: IT-D87 |
# القسم: تقنية المعلومات"). It names the document, it never answers about its content: "What was agreed with Partner X?"
# once got "Sender: Partner X | Type: Incoming letter" as the whole answer. The LLM still reads it (excerpts).
_META_LABELS = {normalize(x) for x in (
    "ref", "reference", "date", "sender", "recipient", "to", "from", "type", "party", "subject", "document no.",
    "document no", "department", "version", "status", "owner", "classification", "level", "الرقم", "التاريخ",
    "الجهة", "الجهة المرسلة", "الجهة المستلمة", "الجهة المرسل اليها", "الجهة المرسل إليها", "موجه الى", "موجّه إلى", "نوع الوثيقة", "رقم الوثيقة", "القسم", "الإصدار",
    "الحالة", "المالك", "التصنيف", "المستوى", "الموضوع")}


def _is_meta_line(sentence: str) -> bool:
    cells = [c.strip() for c in normalize(sentence).split("|") if c.strip()]
    labels = [c.split(":", 1)[0].strip() for c in cells if ":" in c]
    if not cells or len(labels) != len(cells) or not all(label in _META_LABELS for label in labels):
        return False
    # one field alone is metadata only when its value is short ("التاريخ: 2026-05-10"), not a sentence after a label
    return len(cells) > 1 or len(cells[0].split(":", 1)[1].split()) <= 4


def candidate_sentences(hit: dict, skip: set[str]) -> list[str]:
    return [s for s in split_sentences(hit.get("text", ""))
            if len(s.split()) >= MIN_SENTENCE_WORDS and normalize(s) not in skip
            and not _SUBJECT_LINE.match(normalize(s)) and not _is_title_line(s, hit.get("title", ""))]


def quotable_sentences(hit: dict, skip: set[str]) -> list[str]:
    """The sentences that may be shown as the answer itself: no letterhead or cover-grid line."""
    return [s for s in candidate_sentences(hit, skip) if not _is_meta_line(s)]


def best_sentences(question: str, hits: list[dict], k: int = 2, skip: set[str] | None = None) -> list[dict]:
    """Best sentences across the passages. Each: {coverage, sentence, hit_index}. Sorted best first.
    Boilerplate (see boilerplate()) is skipped; pass skip= when scoring a subset of the results."""
    q = terms(question)
    skip = boilerplate(hits) if skip is None else skip
    scored = []
    for i, h in enumerate(hits):
        for s in quotable_sentences(h, skip):
            if len(s.split()) <= MAX_QUOTE_WORDS:
                scored.append({"coverage": _coverage(q, s), "sentence": s, "hit_index": i})
    scored.sort(key=lambda x: (x["coverage"], -x["hit_index"]), reverse=True)
    return scored[:k]


def _numbers(sentence: str) -> set[str]:
    return {n for n in _NUM.findall(normalize(sentence)) if len(n) > 1 and not _YEAR.match(n)}


def detect_conflict(question: str, hits: list[dict]) -> list[int] | None:
    """Two different non-superseded documents whose best sentences talk about the question
    but give different numbers -> conflict. Returns the two hit indexes, or None."""
    q = terms(question)
    skip = boilerplate(hits)
    per_doc: dict[str, tuple[float, set[str], int]] = {}
    for i, h in enumerate(hits[:6]):
        if h.get("status") in ("superseded", "draft"):
            continue
        for s in candidate_sentences(h, skip):
            cov, nums = _coverage(q, s), _numbers(s)
            if cov >= 0.34 and nums:
                doc = h["documentId"]
                if doc not in per_doc or cov > per_doc[doc][0]:
                    per_doc[doc] = (cov, nums, i)
    docs = list(per_doc.values())
    for a in range(len(docs)):
        for b in range(a + 1, len(docs)):
            if docs[a][1].isdisjoint(docs[b][1]):
                return [docs[a][2], docs[b][2]]
    return None


# Kinds of quantity a fact can be stated in, Arabic and English (text is normalize()d first: ة->ه, أ->ا).
_UNITS = {
    "month": r"شهر|شهرا|شهور|اشهر|months?",
    "year": r"سنه|سنوات|اعوام|years?",
    "week": r"اسبوع|اسبوعا|اسابيع|weeks?",
    "day": r"يوم|يوما|ايام|days?",
    "hour": r"ساعه|ساعات|hours?",
    "money": r"دينار|دنانير|jod|dinars?",
    "trainee": r"متدرب|متدربا|متدربين|trainees?",
    "percent": r"%|بالمئه|بالمائه|percent",
}
_QTY = [(u, re.compile(rf"(?<![\d,.])(\d[\d,]*)\s*(?:{p})(?![^\W\d_])")) for u, p in _UNITS.items()]
_QTY_MONEY_FIRST = re.compile(r"(?:\bjod|دينار)\s*(\d[\d,]*)")
def quantities(sentence: str) -> dict[str, set[str]]:
    """{"month": {"12"}, "money": {"15000"}} for "مدة الاتفاقية 12 شهرا ... 15,000 دينار"."""
    s, found = normalize(sentence), {}
    for unit, rx in _QTY:
        for m in rx.finditer(s):
            found.setdefault(unit, set()).add(m.group(1).replace(",", ""))
    for m in _QTY_MONEY_FIRST.finditer(s):
        found.setdefault("money", set()).add(m.group(1).replace(",", ""))
    return found


# A source that itself reports a disagreement ("your letter says 6 months, while the minutes say 12 months;
# please clarify"). Measured (tools/conflict_probe.py): comparing quantities across documents by meaning cannot
# tell a real conflict (cosine 0.69) from two different facts of one topic (two bids, two thresholds: up to 0.81),
# so only this explicit, cheap signal is used beside detect_conflict().
_DISCREPANCY = re.compile(r"(توضيح|تعارض|تناقض|اختلاف|يختلف|تختلف|خلاف|discrepanc|conflict|inconsisten|clarif)")
_CONTRAST = re.compile(r"(بينما|في حين|whereas|however)")
_FACT_UNITS = ("month", "year", "week", "day", "hour", "money")
_WINDOW = 200                # characters each side of "بينما"/"whereas"


def detect_reported_conflict(hits: list[dict]) -> list[int] | None:
    """A current document that names a discrepancy and gives two different values of the same duration or amount
    on the two sides of "بينما / whereas" -> conflict. Returns [that hit, a hit of another document holding one
    of the two values] (or just [that hit]), or None. No embedding, no LLM."""
    current = [(i, h) for i, h in enumerate(hits[:6]) if h.get("status") not in ("superseded", "draft")]
    for i, h in current:
        raw = h.get("text") or ""
        if not _DISCREPANCY.search(normalize(raw)):
            continue
        body = normalize(_CHUNK_HEADER.sub("", raw))
        for m in _CONTRAST.finditer(body):
            before = quantities(body[max(0, m.start() - _WINDOW):m.start()])
            after = quantities(body[m.end():m.end() + _WINDOW])
            for unit in _FACT_UNITS:
                if unit in before and unit in after and before[unit].isdisjoint(after[unit]):
                    values = before[unit] | after[unit]
                    other = [j for j, g in current if g["documentId"] != h["documentId"]
                             and quantities(g.get("text") or "").get(unit, set()) & values]
                    return [i] + other[:1]
    return None


def answer_shows_conflict(answer: str, cited: list[dict]) -> bool:
    """The written answer gives two values of the same duration or amount, each from a different current document it
    cites ("12 months starting April 1, 2026, but a later letter confirmed ... 6 months"): that is a conflict, whatever
    the small LLM concludes about it (it once added "These sources do not contradict"). Works across languages: the
    values are compared, not the words."""
    shown = quantities(answer or "")
    current = [h for h in cited if h.get("status") not in ("superseded", "draft")]
    for unit in _FACT_UNITS:
        values = shown.get(unit, set())
        if len(values) < 2:
            continue
        holders = {}
        for h in current:
            for v in quantities(h.get("text") or "").get(unit, set()) & values:
                holders.setdefault(v, set()).add(h["documentId"])
        found = [docs for docs in holders.values()]
        if len(holders) >= 2 and len(set().union(*found)) >= 2:
            return True
    return False


_WANTS_EN = re.compile(r"(بالانجليزي|بالانجليزيه|بالانكليزي|انجليزي|انكليزي|\benglish\b)")
_WANTS_AR = re.compile(r"(بالعربي|بالعربيه|عربي|\barabic\b)")


def wanted_language(question: str) -> str | None:
    """"بدي دليل الموظف بالانجليزي" -> "en". None when the question names no language."""
    q = normalize(question)
    if _WANTS_EN.search(q):
        return "en"
    if _WANTS_AR.search(q):
        return "ar"
    return None


def diversify(hits: list[dict], k: int = 8, per_document: int = 2) -> list[dict]:
    """The best k results, where one document takes at most per_document of the first places.

    A long manual cut into 150 passages otherwise fills every place with passages that only share the topic, and the
    short document that answers ends up out of what the LLM reads. Soft: when there are not enough other documents,
    the extra passages of the same document come back, after the others, in their order. Nothing is dropped from k."""
    first, later, taken = [], [], {}
    for h in hits:
        doc = h.get("documentId")
        if taken.get(doc, 0) < per_document:
            taken[doc] = taken.get(doc, 0) + 1
            first.append(h)
        else:
            later.append(h)
    return (first + later)[:k]


def choose_level(question: str, hits: list[dict], llm_available: bool,
                 similarity=None) -> tuple[int, str]:
    """(level, reason). The user never sees this; it only decides how much work to do.
    similarity: optional zero-argument function -> cosine(question, best result). Only called when the words
    alone are not enough, because it costs one embedding on CPU."""
    q = normalize(question)
    if _FOLLOWUP.search(q):
        return 0, "followups"
    if _FILE_ASK.search(q):
        return 0, "documents"
    if not hits:
        return 0, "no_evidence"
    best = best_sentences(question, hits, k=1)
    coverage = best[0]["coverage"] if best else 0.0
    explain = bool(_EXPLAIN.search(q))
    if coverage < MIN_COVERAGE:
        sim = similarity() if similarity else None
        if sim is None or sim < MIN_SIMILARITY:
            return 0, "no_evidence"                  # nothing in the results is about the question
        # same meaning, different words (other language, dialect): no sentence to quote
        return (2, "semantic_match") if llm_available else (0, "semantic_match")
    if llm_available and (explain or detect_conflict(question, hits)):
        return 2, "needs_synthesis"
    if coverage >= CLEAR_COVERAGE:
        return 1, "clear_sentence"
    # related, but no single sentence answers it: the LLM writes it, or (no LLM) the closest documents are listed
    return (2, "weak_match") if llm_available else (0, "weak_match")


# Document kinds a question can ask for by name. When it does, at least one cited source must be that kind of
# document (its title or the passage the LLM read says so); otherwise the LLM presented another document as it.
# Measured case: "شو نتيجة التدقيق عالمشتريات؟" asked by a user who may not open the audit report: the audit never
# reached the AI (filtered in SQL), and the small model answered from the Q3 procurement report as "the audit result".
# Only words that name one kind of document and nothing else: "مراجعة" (also quality review), "محاضر" (also lecturer)
# and "عقد" (also "was held") are left out on purpose.
_KINDS = {
    "audit": ("تدقيق", "مدقق", "audit"),
    "minutes": ("محضر",),
}


def kind_not_in_sources(question: str, sources: list[str]) -> str | None:
    """The kind of document the question names that none of the sources is, or None (also when it names none)."""
    q = normalize(question)
    text = " ".join(normalize(s) for s in sources)
    for kind, words in _KINDS.items():
        if any(w in q for w in words) and not any(w in text for w in words):
            return kind
    return None
