# ai-service/ingest/extract.py
"""Read .docx and .pdf files into pages of text (Data & Indexing, Task 2).

    extract_pages(path) -> [{"page": 1, "text": "...", "ocr_conf": None,
                             "needs_ocr": False, "has_images": False}]

needs_ocr is True when a page has fewer than 20 non-space characters. A short
.docx page with no pictures is not marked: there is nothing on it to OCR.

Needs python-docx, plus pdftotext and pdfimages (poppler-utils).

Run from the ai-service folder:
    python -m ingest.extract FILE
    python -m ingest.extract --manifest ../CAVT_Dummy_Dataset/manifest.csv
"""
from __future__ import annotations

import argparse
import csv
import os
import re
import subprocess
import sys
import unicodedata
import zipfile
import zlib
from collections import Counter
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.opc.exceptions import PackageNotFoundError
from docx.oxml.ns import qn
from docx.table import Table

MIN_CHARS = 20
TIMEOUT_SECONDS = 120
SUPPORTED = (".docx", ".pdf")
PAGE_BREAK = "\f"
# control characters, and the invisible direction marks pdftotext puts around Arabic
JUNK = re.compile("[\x00-\x08\x0b-\x1f\x7f\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]")
# Some PDFs give the lam-alef glyph reversed: "الإجراء" comes out as "اإلجراء"
BROKEN_LAM_ALEF = re.compile("ا[أإآ]ل")
# Arabic letters, and the marks (tashkeel) that sit on them
LETTERS = "\u0621-\u064a"
MARKS = "\u064b-\u065f\u0670"
WORD = re.compile(f"[{LETTERS}{MARKS}]+")
# a mark with no letter before it: pdftotext leaves the damma of "يُسجَّل" in front of the word
ORPHAN_MARK = re.compile(f"(?<![{LETTERS}{MARKS}])[{MARKS}]+")
# pdftotext puts a punctuation mark of a right-to-left line before the word that follows it:
# "الدوام :الرسمي" and "السنوية .ولا" -> "الدوام: الرسمي", "السنوية. ولا"
STRAY_PUNCTUATION = re.compile(f"(?<=[{LETTERS}0-9]) ([.،؛:؟!])(?=[{LETTERS}])")
# "المادة :55يسجل" -> "المادة 55: يسجل"
ARTICLE_NUMBER = re.compile(f"\\b(المادة|الفصل|الباب|البند|المواد)[ \\t]*:(\\d+)[ \\t]*(?=[{LETTERS}])")
# placeholder kept while reading a .docx, to know which page each picture is on
IMAGE_MARK = re.compile("\ue000([^\ue001]*)\ue001")
IMAGE_TAGS = (qn("a:blip"), "{urn:schemas-microsoft-com:vml}imagedata")
FALLBACK = "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"


def extract_pages(path: str | os.PathLike) -> list[dict]:
    """Raises ValueError (not allowed / unsupported), FileNotFoundError or RuntimeError."""
    path = check_allowed(path)
    if not path.is_file():
        raise FileNotFoundError(f"not a file: {path.name}")
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        texts = _pdf_texts(path)
        pictured = _pdf_image_pages(path)
        reference = _reference_words(path)
        pages, header = [], None          # a table that goes on to the next page keeps its column names
        for number, text in enumerate(texts, start=1):
            text, header = pdf_tables(repair_arabic(clean_text(text), reference[number - 1]
                                                    if number <= len(reference) else None), header)
            pages.append((text, number in pictured))
    elif suffix == ".docx":
        pages = [(IMAGE_MARK.sub("", text), bool(IMAGE_MARK.search(text)))
                 for text in _docx_raw_pages(_open_docx(path))]
    else:
        raise ValueError(f"unsupported file type: {path.suffix or '(none)'}")
    return [_page(number, clean_text(text), has_images, suffix)
            for number, (text, has_images) in enumerate(pages, start=1)]


def docx_page_images(path: str | os.PathLike) -> dict[int, list[tuple[str, bytes]]]:
    """{page number: [(file suffix, picture bytes)]} for pictures stored inside a .docx.

    Linked (external) pictures are never fetched.
    """
    document = _open_docx(check_allowed(path))
    pictures: dict[int, list[tuple[str, bytes]]] = {}
    for number, text in enumerate(_docx_raw_pages(document), start=1):
        for rel_id in IMAGE_MARK.findall(text):
            part = document.part.related_parts.get(rel_id)
            if part is not None:
                suffix = Path(str(part.partname)).suffix.lower()
                pictures.setdefault(number, []).append((suffix, part.blob))
    return pictures


def check_allowed(path: str | os.PathLike) -> Path:
    """Block answer_key and _answer_key, also through '..', symlinks or letter case."""
    path = Path(path)
    resolved = path.resolve()
    for candidate in (path.absolute(), resolved):
        if any("answer_key" in part.casefold() for part in candidate.parts):
            raise ValueError("refusing to read from answer_key")
    return resolved


def has_broken_lam_alef(text: str) -> bool:
    """True if a PDF text layer shows reversed lam-alef; "لا" is then unreliable too."""
    return bool(BROKEN_LAM_ALEF.search(text))


def clean_text(text: str) -> str:
    text = JUNK.sub("", unicodedata.normalize("NFKC", text))
    return "\n".join(line.rstrip() for line in text.split("\n")).strip("\n")


def _key(word: str) -> str:
    return re.sub(f"[{MARKS}]", "", word)


def _reference_words(path: Path) -> list[Counter]:
    """Per page, the words PyMuPDF reads when it is not allowed to invent spaces.

    pdftotext measures the gap between glyphs. A letter with its own mark glyph (shadda, damma,
    the hamza of ؤ) leaves a gap, and it writes a space inside the word: "يُسجَّل" becomes "يسَّج ل",
    "المؤسسة" becomes "المو سسه". PyMuPDF with TEXT_INHIBIT_SPACES only writes the spaces that are
    in the file, so its words are whole. Its line order is worse, which is why pdftotext stays the
    text and this is only a list of words. [] when PyMuPDF is not installed or cannot read the file.
    """
    try:
        import pymupdf
        flags = getattr(pymupdf, "TEXT_INHIBIT_SPACES", 2)
        with pymupdf.open(str(path)) as document:
            return [Counter(_key(word) for word in WORD.findall(
                unicodedata.normalize("NFKC", page.get_text("text", flags=flags))))
                    for page in document]
    except Exception:  # a missing library or a file it cannot open: the text is used as it is
        return []


def repair_arabic(text: str, reference: Counter | None = None) -> str:
    """Undo what pdftotext does to Arabic: orphan marks, split words, and punctuation on the wrong side.

    reference = the words of the same page (see _reference_words). Two neighbouring words are
    joined only when their joined form is on the page more often than either of them alone, so
    two real words are never glued.
    """
    text = ORPHAN_MARK.sub("", text)
    text = STRAY_PUNCTUATION.sub(r"\1 ", text)
    text = ARTICLE_NUMBER.sub(r"\1 \2: ", text)
    if reference:
        text = "\n".join(_join_split_words(line, reference) for line in text.split("\n"))
    return text


def _join_split_words(line: str, reference: Counter) -> str:
    """Remove the space inside a word that was cut in two (or three) pieces."""
    words = list(WORD.finditer(line))
    drop: list[int] = []         # positions of the spaces to remove
    i = 0
    while i < len(words):
        for count in (3, 2):
            group = words[i:i + count]
            if len(group) < count or any(line[a.end():b.start()] != " "
                                         for a, b in zip(group, group[1:])):
                continue
            keys = [_key(word.group()) for word in group]
            if reference["".join(keys)] > max(reference[key] for key in keys):
                drop += [word.end() for word in group[:-1]]
                i += count - 1
                break
        i += 1
    return "".join(char for position, char in enumerate(line) if position not in set(drop))


def _page(number: int, text: str, has_images: bool, suffix: str) -> dict:
    short = len("".join(text.split())) < MIN_CHARS
    needs_ocr = short and (has_images or suffix != ".docx")
    return {"page": number, "text": text, "ocr_conf": None,
            "needs_ocr": needs_ocr, "has_images": has_images}


# ---- PDF ----

def _run_tool(command: list[str]) -> str:
    try:
        result = subprocess.run(command, capture_output=True, timeout=TIMEOUT_SECONDS)
    except FileNotFoundError:
        raise RuntimeError(f"{command[0]} not found: sudo apt install poppler-utils") from None
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"{command[0]} timed out") from None
    if result.returncode != 0:
        raise RuntimeError(f"{command[0]} could not read the PDF")
    return result.stdout.decode("utf-8", "replace")


def _pdf_texts(path: Path) -> list[str]:
    command = ["pdftotext", "-layout", "-enc", "UTF-8", str(path), "-"]
    pages = _run_tool(command).split(PAGE_BREAK)
    if len(pages) > 1 and not pages[-1].strip():
        pages.pop()  # pdftotext ends every page with a form feed
    return pages


def _pdf_image_pages(path: Path) -> set[int]:
    rows = (line.split() for line in _run_tool(["pdfimages", "-list", str(path)]).splitlines())
    return {int(row[0]) for row in rows if row and row[0].isdigit()}


# ---- PDF tables ----
# pdftotext -layout keeps a table's rows on their lines, its cells apart by runs of spaces. Later every line is
# folded into one run of words ("الدورة عدد الساعات ... السلامة المهنية الأساسية 16 90 20 الإسعافات الأولية 12"),
# so which number belonged to which course was lost (a question on the basic safety course got 12 hours, the first
# aid course's, instead of 16). A table is written out here the way a Word table is: "Column: Value | ...".
_CELL_GAP = re.compile(r"\s{3,}")
TABLE_CELL_MAX_WORDS = 8          # a cell is short; a justified paragraph with wide gaps is not a table
_ARABIC = re.compile(r"[\u0600-\u06FF]")


_FLIPPED_CODE = re.compile(r"^([\u0600-\u06FF]+)(\d+)-$")   # "ع-001" comes out of an Arabic PDF as "ع001-"


def _cells(line: str) -> list[str]:
    return [_FLIPPED_CODE.sub(r"\1-\2", c.strip()) for c in _CELL_GAP.split(line.strip()) if c.strip()]


def _is_row(cells: list[str]) -> bool:
    return len(cells) >= 3 and all(len(c.split()) <= TABLE_CELL_MAX_WORDS for c in cells)


def _logical(rows: list[list[str]]) -> list[list[str]]:
    """pdftotext lays an Arabic table out left to right, so its first column comes last: put it back first."""
    arabic = sum(bool(_ARABIC.search(c)) for c in rows[0]) * 2 > len(rows[0])    # the header row tells
    return [r[::-1] for r in rows] if arabic else rows


def _table_lines(rows: list[list[str]], last_header: list[str] | None) -> tuple[list[str], list[str] | None]:
    """(lines, column names). A block that starts with data (a number in its first row) and is as wide as the
    table before it is that table going on from the previous page: it has no header row of its own."""
    width = len(rows[0])
    if last_header and len(last_header) == width and any(_DIGIT.search(c) for c in rows[0]):
        arabic = sum(bool(_ARABIC.search(c)) for c in last_header) * 2 > width
        rows = [r[::-1] for r in rows] if arabic else rows       # laid out like the page before
        return [" | ".join(f"{h}: {v}" for h, v in zip(last_header, r)) for r in rows], last_header
    rows = _logical(rows)
    labels = all(_label(r[i]) for r in rows for i in range(0, width, 2))
    if width % 2 == 0 and labels and any(_DIGIT.search(r[i]) for r in rows for i in range(1, width, 2)):
        return [" | ".join(f"{r[i]}: {r[i + 1]}" for i in range(0, width, 2)) for r in rows], last_header
    header, data = rows[0], rows[1:]
    return [" | ".join(f"{h}: {v}" for h, v in zip(header, r)) for r in data], header


def pdf_tables(text: str, header: list[str] | None = None) -> tuple[str, list[str] | None]:
    """Blocks of 2+ consecutive lines with the same number (3+) of short cells become "Column: Value" lines.
    Returns the text and the last table's column names (for the next page)."""
    lines, out, i = text.split("\n"), [], 0
    while i < len(lines):
        first = _cells(lines[i])
        j, rows = i + 1, [first]
        if _is_row(first):
            while True:
                k = j
                while k < len(lines) and not lines[k].strip() and k - j < 1:   # one blank line between two rows
                    k += 1                                                    # (a letterhead grid: Ref/Date, Sender/Type)
                if k < len(lines) and len(c := _cells(lines[k])) == len(first) and _is_row(c):
                    rows.append(c)
                    j = k + 1
                else:
                    break
        if len(rows) >= 2:
            table, header = _table_lines(rows, header)
            out += table
        else:
            out.append(lines[i])
            j = i + 1
        i = j
    return "\n".join(out), header


# ---- Word ----

def _open_docx(path: Path):
    try:
        return Document(str(path))
    # damaged zip data raises zlib.error, damaged XML raises lxml's SyntaxError subclass
    except (PackageNotFoundError, zipfile.BadZipFile, zlib.error, SyntaxError, KeyError):
        raise RuntimeError(f"not a valid .docx file: {path.name}") from None


def _docx_raw_pages(document) -> list[str]:
    """One string per page, still holding the picture marks."""
    sections = list(document.sections)
    ended_sections = 0
    parts: list[str] = []
    for block in _blocks(document.element.body):
        if block.tag == qn("w:tbl"):
            marks = "".join(_image_mark(n) for n in block.iter(*IMAGE_TAGS) if not _skip(n))
            parts.append(_table_text(Table(block, document._body)) + marks)
            continue
        if parts and _has_page_break_before(block):
            parts.append(PAGE_BREAK)
        parts.append(_paragraph_text(block))
        if block.find(f"{qn('w:pPr')}/{qn('w:sectPr')}") is not None:
            ended_sections += 1
            same_page = (WD_SECTION.CONTINUOUS, WD_SECTION.NEW_COLUMN)
            if (ended_sections < len(sections)
                    and sections[ended_sections].start_type not in same_page):
                parts.append(PAGE_BREAK)

    pages = "\n".join(parts).split(PAGE_BREAK)
    while len(pages) > 1 and not pages[-1].strip():
        pages.pop()  # a break at the very end adds no page
    return pages


def _blocks(container):
    """Paragraphs and tables in document order, including those in content controls."""
    for child in container:
        if child.tag in (qn("w:p"), qn("w:tbl")):
            yield child
        elif child.tag in (qn("w:sdt"), qn("w:sdtContent"), qn("w:customXml")):
            yield from _blocks(child)


def _has_page_break_before(paragraph) -> bool:
    flag = paragraph.find(f"{qn('w:pPr')}/{qn('w:pageBreakBefore')}")
    return flag is not None and flag.get(qn("w:val")) not in ("0", "false")


def _skip(node) -> bool:
    """Tab-stop settings, and the duplicate copy Word keeps for text boxes and drawings."""
    return (node.getparent().tag == qn("w:tabs")
            or any(a.tag == FALLBACK for a in node.iterancestors()))


def _image_mark(node) -> str:
    rel_id = node.get(qn("r:embed")) or node.get(qn("r:id")) or node.get(qn("r:link")) or ""
    return f"\ue000{rel_id}\ue001"


def _paragraph_text(paragraph) -> str:
    """Text of one paragraph; a manual page break becomes PAGE_BREAK."""
    out = []
    tags = [qn(t) for t in ("w:t", "w:tab", "w:br", "w:cr", "w:noBreakHyphen")]
    for node in paragraph.iter(*tags, *IMAGE_TAGS):
        if _skip(node):
            continue
        if node.tag == qn("w:t"):
            out.append(node.text or "")
        elif node.tag == qn("w:tab"):
            out.append("\t")
        elif node.tag == qn("w:noBreakHyphen"):
            out.append("-")
        elif node.tag in IMAGE_TAGS:
            out.append(_image_mark(node))
        else:
            out.append(PAGE_BREAK if node.get(qn("w:type")) == "page" else "\n")
    return "".join(out)


def _cell_text(cell) -> str:
    texts = (_table_text(Table(b, cell)) if b.tag == qn("w:tbl") else _paragraph_text(b)
             for b in _blocks(cell._tc))
    return " ".join(IMAGE_MARK.sub("", " ".join(texts)).split())  # one line


_DIGIT = re.compile(r"\d")


def _label(text: str) -> bool:
    return bool(text) and len(text.split()) <= 3 and not _DIGIT.search(text)


def _key_value_rows(rows) -> list[str] | None:
    """A cover or letterhead grid has no header row: every row is "Name | Value | Name | Value"
    ("رقم الوثيقة | IT-D87 | القسم | تقنية المعلومات", "Ref | MIN/2026/0018 | Date | 2026-07-02").
    Read with its first row as column names it came out as "رقم الوثيقة: الإصدار | IT-D87: 1", so the version,
    date, status and owner were lost. Only with 4+ columns: a 2-column table ("الجهة | التحويلة") is a real table."""
    texts = [[_cell_text(c) for c in cells] for cells in rows]
    width = len(texts[0])
    if width < 4 or width % 2 or any(len(r) != width for r in texts):
        return None
    if not all(_label(r[i]) for r in texts for i in range(0, width, 2)):
        return None
    if not any(_DIGIT.search(r[i]) for r in texts for i in range(1, width, 2)):
        return None                       # names in every other column, but no value looks like one
    return [" | ".join(f"{r[i]}: {r[i + 1]}" for i in range(0, width, 2) if r[i + 1]) for r in texts]


def _table_text(table: Table) -> str:
    """One line per data row: "Column: Value | Column: Value" (first row = column names).
    A cover grid with names and values side by side is read row by row (_key_value_rows)."""
    rows = [row.cells for row in table.rows]
    if not rows:
        return ""
    if (pairs := _key_value_rows(rows)) is not None:
        return "\n".join(line for line in pairs if line)
    header = [_cell_text(cell) for cell in rows[0]]
    lines = []
    for cells in rows[1:]:
        parts = []
        for i, cell in enumerate(cells):
            if i and cell._tc is cells[i - 1]._tc:
                continue  # a merged cell is listed once
            value = _cell_text(cell)
            if value:
                name = header[i] if i < len(header) else ""
                parts.append(f"{name}: {value}" if name else value)
        if parts:
            lines.append(" | ".join(parts))
    # no data rows: keep the only row
    return "\n".join(lines) or " | ".join(dict.fromkeys(name for name in header if name))


# ---- command line ----

def _locate(folder: Path, names: list[str]) -> tuple[str | None, Path | None]:
    """(listed name, existing file). Paths may start at the dataset folder or its parent."""
    for name in names:
        relative = name.replace("\\", "/")
        for base in (folder, folder.parent):
            if (base / relative).is_file():
                return name, base / relative
    return (names[0] if names else None), None


def check_manifest(manifest: str | os.PathLike, verbose: bool = False) -> int:
    """Read every .docx / .pdf listed in manifest.csv, and nothing else. Writes nothing."""
    manifest = check_allowed(manifest)
    if not manifest.is_file():
        print(f"manifest not found: {manifest.name} "
              "(from ai-service use --manifest ../CAVT_Dummy_Dataset/manifest.csv)")
        return 2
    with manifest.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        columns = reader.fieldnames or []
        rows = list(reader)

    entries = []
    for line, row in enumerate(rows, start=2):
        values = [v.strip() for v in row.values() if isinstance(v, str)]
        if any("answer_key" in v.casefold() for v in values):
            continue  # answer_key rows are ignored, never opened
        names = [v for v in values if v.lower().endswith(SUPPORTED)]
        entries.append((line, *_locate(manifest.parent, names)))

    if not any(path for _, _, path in entries):
        listed = [name for _, name, _ in entries if name]
        if listed:
            print(f"none of the {len(listed)} .docx/.pdf files listed in {manifest.name} "
                  f"were found; first one: {listed[0]}")
        else:
            print(f"no .docx or .pdf path in {manifest.name}; "
                  f"columns are: {', '.join(columns) or '(none)'}")
        return 2

    counts = {".docx": 0, ".pdf": 0}
    ocr, broken, failed = [], [], []
    for line, name, path in entries:
        if path is None:
            failed.append(f"line {line}: " + (f"file not found: {name}" if name
                                              else "no .docx or .pdf path"))
            continue
        try:
            pages = extract_pages(path)
        except (OSError, ValueError, RuntimeError) as error:
            failed.append(f"line {line} ({name}): {error}")
            continue
        counts[path.suffix.lower()] += 1
        if any(p["needs_ocr"] for p in pages):
            ocr.append(name)
        if any(has_broken_lam_alef(p["text"]) for p in pages):
            broken.append(name)

    print(f"rows: {len(entries)} | docx: {counts['.docx']} | pdf: {counts['.pdf']} | "
          f"need OCR: {len(ocr)} | broken Arabic: {len(broken)} | failed: {len(failed)}")
    if verbose:
        for label, items in (("OCR   ", ocr), ("BROKEN", broken), ("FAIL  ", failed)):
            for item in items:
                print(" ", label, item, file=sys.stderr)
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Extract text pages from .docx and .pdf")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("file", nargs="?")
    target.add_argument("--manifest")
    parser.add_argument("-v", "--verbose", action="store_true",
                        help="with --manifest: list the files behind the counts")
    args = parser.parse_args(argv)
    try:
        if args.manifest:
            return check_manifest(args.manifest, args.verbose)
        pages = extract_pages(args.file)
    except (OSError, ValueError, RuntimeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    for page in pages:
        print(f"--- page {page['page']} (needs_ocr={page['needs_ocr']}, "
              f"has_images={page['has_images']}) ---\n{page['text']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
