# eval/eval_retrieval_smoke.py
"""Smoke check of extract -> OCR -> chunk against the team's questions (Task 6).

No models, no database, nothing written, answer_key never opened. Ranking here is
a small keyword search (BM25). It shows whether the text a question needs survives
ingestion; it says nothing about how good the real search is.

Run from the repository root:
    python -B eval/eval_retrieval_smoke.py --limit 5 --max-ocr-pages 2
"""
from __future__ import annotations

import argparse
import csv
import importlib
import json
import logging
import math
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ai-service"))

from ingest.extract import check_allowed, has_broken_lam_alef  # noqa: E402
from ingest.pipeline import manifest_documents, run_manifest  # noqa: E402

QUESTION_FIELDS = ("question", "query", "q", "prompt", "text")
SOURCE_FIELDS = ("expected_sources", "expected_source", "expected_docs", "expected_doc",
                 "expected_doc_ids", "expected_doc_id", "relevant_docs", "doc_ids",
                 "doc_id", "document_id", "sources", "source", "file")
COVERED = 0.5  # share of a question's words that one retrieved chunk must contain
PRESENTATION_FORMS = re.compile("[\ufb50-\ufdff\ufe70-\ufefc]")
CONTROL_MARKS = re.compile("[\x00-\x08\x0b-\x1f\x7f\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]")
STOPWORDS = ("شو ما ماذا هو هي هل في من على علي عن الى إلى او أو ان أن مع كم متى كيف وين اين أين "
             "قديش ليش مين اللي الذي التي هذا هذه و يا the a an is are of to in on for and or "
             "what which who when where how does do")


# ---- text ----

def fallback_normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = re.sub("[\u064b-\u065f\u0670\u0640]", "", text)
    table = str.maketrans("أإآٱىةؤئ٠١٢٣٤٥٦٧٨٩", "ااااي" + "هوي" + "0123456789")
    return text.translate(table).casefold()


def load_normalizer():
    """The project's normalizer if it can be found, otherwise a small built-in one."""
    try:
        module = importlib.import_module("app.normalize")
    except Exception:  # not there, or it needs something that is not installed
        module = None
    for name in ("normalize", "normalize_arabic", "normalize_text"):
        function = getattr(module, name, None)
        if callable(function):
            try:
                if isinstance(function("إجراء"), str):
                    return function, f"app.normalize.{name}"
            except Exception:
                continue
    return fallback_normalize, "built-in fallback (no usable function in app.normalize)"


def terms(text: str, normalize) -> list[str]:
    words = []
    for word in re.findall(r"\w+", normalize(text)):
        for prefix in ("وال", "بال", "كال", "فال", "لل", "ال"):
            if word.startswith(prefix) and len(word) - len(prefix) >= 2:
                word = word[len(prefix):]
                break
        words.append(word)
    return words


def arabic_health(chunks: list[dict], normalize) -> dict[str, int]:
    """Number of chunks affected by each problem."""
    def unstable(text):
        once = normalize(text)
        return normalize(once) != once

    checks = {"presentation forms": PRESENTATION_FORMS.search,
              "direction/control marks": CONTROL_MARKS.search,
              "unreadable characters": lambda t: "\ufffd" in t,
              "reversed lam-alef": has_broken_lam_alef,
              "normalizer not stable": unstable}
    return {name: sum(bool(check(c["text"])) for c in chunks) for name, check in checks.items()}


# ---- questions and expected documents ----

def load_questions(path, question_field: str | None = None, source_field: str | None = None):
    path = check_allowed(path)
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines()
            if line.strip()]
    keys = sorted({key for row in rows for key in row})
    question_field = question_field or next((f for f in QUESTION_FIELDS if f in keys), None)
    source_field = source_field or next((f for f in SOURCE_FIELDS if f in keys), None)
    if question_field not in keys:
        raise ValueError(f"no question field in {path.name}; keys are: {', '.join(keys)} "
                         "(use --question-field)")
    questions = []
    for row in rows:
        text = row.get(question_field)
        if not isinstance(text, str) or not text.strip():
            continue
        expected = row.get(source_field) if source_field else None
        values = []
        for item in expected if isinstance(expected, list) else [expected]:
            values += list(item.values()) if isinstance(item, dict) else [item]
        questions.append({"text": text,
                          "expected": [str(v) for v in values if isinstance(v, (str, int))]})
    return questions, question_field, source_field


def _unique(groups: list[list[str]]) -> list[list[str]]:
    """Drop values shared by several rows (department names and the like)."""
    seen = Counter(value for group in groups for value in set(group))
    return [[value for value in group if seen[value] == 1] for group in groups]


def build_aliases(documents: list[dict], id_rows: list[list[str]] = ()) -> dict[str, str]:
    """{id, path or file name of a document: its source}."""
    sources, groups = [], []
    for document in documents:
        if document["name"]:
            source = document["name"].replace("\\", "/")
            name = PurePosixPath(source)
            sources.append(source)
            values = [*document["values"], source, name.name, name.stem]
            groups.append([v.casefold() for v in values if v])
    aliases = {alias: source for source, group in zip(sources, _unique(groups)) for alias in group}
    for group in _unique([[v.strip().casefold() for v in row if v.strip()] for row in id_rows]):
        found = {aliases[value] for value in group if value in aliases}
        if len(found) == 1:
            source = found.pop()
            for value in group:
                aliases.setdefault(value, source)
    return aliases


def read_id_map(path) -> list[list[str]]:
    if not path or not Path(path).is_file():
        return []
    path = check_allowed(path)
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.reader(handle))[1:]


# ---- ranking ----

def rank(query: list[str], chunk_terms: list[Counter], top_k: int) -> list[int]:
    """Indexes of the best chunks by BM25; chunks with no common word are left out."""
    if not chunk_terms:
        return []
    frequency = Counter(word for counts in chunk_terms for word in counts)
    average = sum(sum(c.values()) for c in chunk_terms) / len(chunk_terms) or 1
    scores = []
    for index, counts in enumerate(chunk_terms):
        length = sum(counts.values())
        score = 0.0
        for word in set(query):
            tf = counts[word]
            if tf:
                idf = math.log(1 + (len(chunk_terms) - frequency[word] + 0.5)
                               / (frequency[word] + 0.5))
                score += idf * tf * 2.5 / (tf + 1.5 * (0.25 + 0.75 * length / average))
        if score:
            scores.append((-score, index))
    return [index for _, index in sorted(scores)[:top_k]]


def measure_questions(questions, chunks, aliases, normalize, top_k):
    stop = set(terms(STOPWORDS, normalize))
    chunk_terms = [Counter(terms(c["text"], normalize)) for c in chunks]
    processed = {c["source"] for c in chunks}
    covered = measured = hits = 0
    for question in questions:
        query = [w for w in terms(question["text"], normalize) if w not in stop]
        best = rank(query, chunk_terms, top_k)
        wanted = set(query)
        if wanted and any(len(wanted & set(chunk_terms[i])) / len(wanted) >= COVERED for i in best):
            covered += 1
        expected = {aliases.get(value.casefold()) for value in question["expected"]} & processed
        if expected:
            measured += 1
            hits += any(chunks[i]["source"] in expected for i in best)
    return covered, measured, hits


def percent(part: int, whole: int) -> str:
    return f"{100 * part / whole:.1f}%" if whole else "n/a"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ingestion and retrieval smoke check")
    parser.add_argument("--manifest", default=str(ROOT / "CAVT_Dummy_Dataset" / "manifest.csv"))
    parser.add_argument("--questions", help="default: the CAVT questions for that dataset")
    parser.add_argument("--id-map", help="default: data/cavt_dummy or cavt_hard id_map.csv")
    parser.add_argument("--question-field")
    parser.add_argument("--source-field", help="field naming the expected document")
    parser.add_argument("--limit", type=int, help="only the first N files of the manifest")
    parser.add_argument("--no-ocr", action="store_true")
    parser.add_argument("--max-ocr-pages", type=int, help="OCR at most N pages per file")
    parser.add_argument("--top-k", type=int, default=5)
    args = parser.parse_args(argv)
    if (args.limit is not None and args.limit < 1) or args.top_k < 1:
        parser.error("--limit and --top-k must be at least 1")
    logging.basicConfig(format="%(levelname)s: %(message)s")

    hard = "hard" in Path(args.manifest).resolve().parent.name.casefold()
    questions_path = args.questions or ROOT / "eval" / (
        "questions_cavt_hard.jsonl" if hard else "questions_cavt.jsonl")
    id_map = args.id_map or ROOT / "data" / ("cavt_hard" if hard else "cavt_dummy") / "id_map.csv"
    try:
        # read the small files first, so a mistake shows before the slow part
        questions, question_field, source_field = load_questions(
            questions_path, args.question_field, args.source_field)
        documents = manifest_documents(args.manifest)
        aliases = build_aliases(documents, read_id_map(id_map))
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    chunks, pages, failed, files = [], [], 0, 0
    options = {"ocr": not args.no_ocr, "max_ocr_pages": args.max_ocr_pages}
    for document, result, error in run_manifest(documents, args.limit, **options):
        if error:
            failed += 1
            print(f"  FAIL line {document['line']} ({document['name']}): {error}", file=sys.stderr)
            continue
        files += 1
        pages += result["pages"]
        chunks += result["chunks"]
    if not chunks:
        print(f"no chunks were produced (files: {files}, failed: {failed})")
        return 2

    normalize, normalizer_name = load_normalizer()
    empty_pages = sum(not p["text"].strip() for p in pages)
    empty_chunks = sum(not c["text"].strip() for c in chunks)
    covered, measured, hits = measure_questions(questions, chunks, aliases, normalize, args.top_k)

    print(f"files: {files} | failed: {failed}")
    print(f"pages: {len(pages)} | without text: {empty_pages} ({percent(empty_pages, len(pages))})")
    print(f"chunks: {len(chunks)} | empty chunks: {empty_chunks} "
          f"({percent(empty_chunks, len(chunks))})")
    print(f"OCR fallback pages: {sum(p['ocr_conf'] is not None for p in pages)} | "
          f"still need OCR: {sum(p['needs_ocr'] for p in pages)}")
    print("Arabic health (chunks affected): " + " | ".join(
        f"{name} {count}" for name, count in arabic_health(chunks, normalize).items()))
    print(f"normalizer: {normalizer_name}")
    print(f"questions: {len(questions)} (field '{question_field}') | keyword coverage: "
          f"{percent(covered, len(questions))} ({covered}/{len(questions)})")
    if measured:
        print(f"expected document in top {args.top_k}: {hits}/{measured} "
              f"({percent(hits, measured)}), field '{source_field}', processed files only")
    else:
        print(f"expected document in top {args.top_k}: not measured (no question points to "
              f"a processed file; field: {source_field or 'none found'})")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
