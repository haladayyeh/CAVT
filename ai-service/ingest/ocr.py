# ai-service/ingest/ocr.py
"""OCR for the pages that extract_pages() marked needs_ocr (Task 3).

    pages = run_ocr_on_pages(path, extract_pages(path))

The libraries named in the task file: PyMuPDF draws each PDF page at 300 dpi,
pytesseract finds the orientation and reads ara+eng, OpenCV straightens and cleans
(see imageclean.py). A page that does not read sharply is read a few ways and the
reading with the best score (see _score) is kept. With cache_dir, results are saved by
file fingerprint, so an unchanged file is not OCRed again. A .docx has no page
image, so the pictures embedded on the page are read and added after the typed
text. ocr_conf is tesseract's mean word confidence, 0-100 (0.0: no words found).
A page that fails keeps needs_ocr=True.

Needs the tesseract program with ara and eng (osd for turned pages).

Run from the ai-service folder:
    python -m ingest.ocr FILE [--dpi 300] [--max-pages N]
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import logging
import os
import re
import sys
from pathlib import Path

from . import imageclean
from .extract import SUPPORTED, check_allowed, clean_text, docx_page_images, extract_pages

LANGUAGES = "ara+eng"
LOW_CONFIDENCE = 80      # below this the page may be turned
SHARP_CONFIDENCE = 92    # below this the page is also read smaller
GOOD_CONFIDENCE = 80     # below this cleaned copies are also tried
SURE_WORD = 60           # a word tesseract is reasonably sure of
PAGE_MODES = (4, 6)      # tesseract --psm: 4 = one column of blocks, 6 = one single block
SMALLER = (2 / 3, 1 / 2)  # 200 and 150 dpi for a page drawn at 300
SHRINKABLE = 1200        # pixels on the short side; smaller images are not shrunk
DEFAULT_DPI = 300
CACHE_VERSION = "7"      # raise it when the OCR steps change
TIMEOUT_SECONDS = 180
INSTALL_HINT = ("tesseract not found: sudo apt install tesseract-ocr "
                "tesseract-ocr-ara tesseract-ocr-osd")
READABLE_IMAGES = (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".gif", ".webp")
log = logging.getLogger(__name__)


class PageError(RuntimeError):
    """One page could not be read; the other pages go on."""


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def run_ocr_on_pages(path: str | os.PathLike, pages: list[dict], dpi: int = DEFAULT_DPI,
                     batch_size: int = 4, max_pages: int | None = None,
                     cache_dir: str | os.PathLike | None = None) -> list[dict]:
    """Return copies of `pages` with OCR text and confidence filled in.

    max_pages limits how many pages are OCRed; the rest keep needs_ocr=True.
    cache_dir keeps the results; it is saved after every batch_size pages, so a
    long run that is stopped continues where it was.
    Raises ValueError, FileNotFoundError, or RuntimeError if something is missing.
    """
    path = check_allowed(path)
    if not path.is_file():
        raise FileNotFoundError(f"not a file: {path.name}")
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED:
        raise ValueError(f"unsupported file type: {path.suffix or '(none)'}")
    if dpi < 1 or batch_size < 1 or (max_pages is not None and max_pages < 0):
        raise ValueError("dpi and batch_size must be positive, max_pages not negative")

    result = [dict(page) for page in pages]
    # a short .docx page with no pictures has nothing to OCR
    todo = [p for p in result
            if p["needs_ocr"] and (suffix != ".docx" or p.get("has_images"))]
    todo = todo[:max_pages]
    if not todo:
        return result

    cache_file, cached = None, {}
    if cache_dir:
        steps = "clean" if imageclean.available() else "raw"
        name = f"{file_sha256(path)}-{dpi}-{steps}-v{CACHE_VERSION}.json"
        cache_file = Path(cache_dir) / name
        cached = _load_cache(cache_file)
        for page in todo:
            if str(page["page"]) in cached:
                _apply(page, *cached[str(page["page"])], suffix)
        todo = [p for p in todo if str(p["page"]) not in cached]
        if not todo:
            return result

    has_osd = "osd" in _installed_languages()
    pictures = docx_page_images(path) if suffix == ".docx" else {}
    document = _open_pdf(path) if suffix == ".pdf" else None
    try:
        for done, page in enumerate(todo, start=1):
            try:
                if document is not None:
                    images = [_render(document, page["page"], dpi)]
                else:
                    images = _open_pictures(pictures.get(page["page"], []))
                if not images:
                    raise PageError("no picture in a format that can be read")
                scan_dpi = dpi if document is not None else None
                reads = [_read(image, has_osd, scan_dpi) for image in images]
            except PageError as error:
                log.warning("page %s of %s not read: %s", page["page"], path.name, error)
            else:
                text = "\n".join(text for text, _ in reads if text)
                confidence = round(_mean([c for _, values in reads for c in values]), 1)
                cached[str(page["page"])] = [text, confidence]
                _apply(page, text, confidence, suffix)
            if cache_file and (done % batch_size == 0 or done == len(todo)):
                _save_cache(cache_file, cached)
    finally:
        if document is not None:
            document.close()
    return result


def _load_cache(file: Path) -> dict:
    try:
        data = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _save_cache(file: Path, data: dict) -> None:
    try:
        file.parent.mkdir(parents=True, exist_ok=True)
        temporary = file.with_suffix(".tmp")
        temporary.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        temporary.replace(file)
    except OSError as error:  # the cache is only a shortcut
        log.warning("OCR cache not written: %s", error)


def _libraries():
    """PyMuPDF, pytesseract and Pillow, imported only when a page needs OCR."""
    try:
        import pymupdf
        import pytesseract
        from PIL import Image
    except ImportError as error:
        raise RuntimeError(f"OCR library missing: {error.name} "
                           "(python -m pip install pymupdf pytesseract pillow)") from None
    return pymupdf, pytesseract, Image


@contextlib.contextmanager
def _one_thread():
    """One tesseract thread is faster on small machines; restored for the embeddings."""
    before = os.environ.get("OMP_THREAD_LIMIT")
    os.environ["OMP_THREAD_LIMIT"] = "1"
    try:
        yield
    finally:
        if before is None:
            del os.environ["OMP_THREAD_LIMIT"]
        else:
            os.environ["OMP_THREAD_LIMIT"] = before


def _tesseract_call(name: str, image, **options) -> str:
    pytesseract = _libraries()[1]
    try:
        with _one_thread():
            return getattr(pytesseract, name)(image, timeout=TIMEOUT_SECONDS, **options)
    except pytesseract.TesseractNotFoundError:
        raise RuntimeError(INSTALL_HINT) from None
    except pytesseract.TesseractError as error:
        if error.status in (-9, 137):
            raise PageError("tesseract was killed, most likely out of memory") from None
        raise PageError(f"tesseract failed with code {error.status}") from None
    except RuntimeError:
        raise PageError("tesseract timed out") from None
    except MemoryError:
        raise PageError("not enough memory for this page") from None


def _installed_languages() -> set[str]:
    pytesseract = _libraries()[1]
    try:
        found = set(pytesseract.get_languages(config=""))
    except pytesseract.TesseractNotFoundError:
        raise RuntimeError(INSTALL_HINT) from None
    missing = [lang for lang in LANGUAGES.split("+") if lang not in found]
    if missing:
        raise RuntimeError(f"tesseract language data missing: {', '.join(missing)} "
                           "(sudo apt install tesseract-ocr-ara tesseract-ocr-eng)")
    return found


def _open_pdf(path: Path):
    pymupdf = _libraries()[0]
    try:
        return pymupdf.open(path)
    except Exception as error:  # MuPDF raises its own types for damaged files
        raise RuntimeError(f"cannot open the PDF ({type(error).__name__})") from None


def _render(document, number: int, dpi: int):
    pymupdf, _, Image = _libraries()
    try:
        pixmap = document[number - 1].get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY,
                                                 alpha=False)
    except Exception as error:
        raise PageError(f"page could not be drawn ({type(error).__name__})") from None
    return Image.frombytes("L", (pixmap.width, pixmap.height), pixmap.samples)


def _open_pictures(pictures: list[tuple[str, bytes]]) -> list:
    """Grey copies of the pictures embedded in a .docx page."""
    Image = _libraries()[2]
    images = []
    for suffix, data in pictures:
        if suffix not in READABLE_IMAGES:
            continue
        try:
            with Image.open(io.BytesIO(data)) as picture:
                if picture.mode in ("RGBA", "LA", "PA") or "transparency" in picture.info:
                    # see-through parts would turn black and hide black text
                    layer = picture.convert("RGBA")
                    white = Image.new("RGBA", layer.size, "white")
                    images.append(Image.alpha_composite(white, layer).convert("L"))
                else:
                    images.append(picture.convert("L"))
        except (OSError, ValueError, Image.DecompressionBombError):
            continue
    return images


def parse_tsv(tsv: str) -> tuple[str, list[float]]:
    """Text and per-word confidences from tesseract's TSV output."""
    lines: dict[tuple, list[str]] = {}
    confidences = []
    for row in tsv.splitlines()[1:]:
        columns = row.split("\t")
        if len(columns) < 12 or columns[0] != "5":  # level 5 = word
            continue
        confidence, word = float(columns[10]), columns[11].strip()
        if confidence < 0 or not word:
            continue
        lines.setdefault(tuple(columns[1:5]), []).append(word)
        confidences.append(confidence)
    return "\n".join(" ".join(words) for words in lines.values()), confidences


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _ocr(image, dpi: int | None, mode: int = 6) -> tuple[str, list[float]]:
    config = f"--psm {mode}" + (f" --dpi {dpi}" if dpi else "")
    return parse_tsv(_tesseract_call("image_to_data", image, lang=LANGUAGES, config=config))


def _orientation(image, dpi: int | None) -> int:
    """Clockwise degrees (90, 180, 270) needed to put the page upright, else 0."""
    config = "-c min_characters_to_try=5" + (f" --dpi {dpi}" if dpi else "")
    try:
        report = _tesseract_call("image_to_osd", image, config=config)
    except PageError:
        return 0  # too little text to tell
    found = re.search(r"^Rotate: (90|180|270)$", report, re.MULTILINE)
    return int(found.group(1)) if found else 0


def turn_clockwise(image, degrees: int):
    return image.rotate(-degrees, expand=True)  # Pillow turns the other way


def _score(values: list[float]) -> float:
    """How good a reading looks: the sure words, weighted by how sure tesseract is.

    The mean alone prefers a short reading that skipped most of the page, and the
    number of words alone prefers noise. A shadowed or speckled scan read as noise gives
    thousands of "words" and a few hundred of them still pass SURE_WORD by chance, so the
    sure words also count by their share of all words: 220 sure of 1,364 (noise) is worth
    much less than 57 sure of 113 (the real text of the same page).
    """
    if not values:
        return 0.0
    sure = sum(c >= SURE_WORD for c in values)
    return sure * (sure / len(values)) * _mean(values) ** 2


def _smaller(image, scale: float):
    Image = _libraries()[2]
    return image.resize((round(image.width * scale), round(image.height * scale)), Image.LANCZOS)


def _read(image, has_osd: bool, dpi: int | None) -> tuple[str, list[float]]:
    """Read one page image in a few ways and keep the reading with the best score.

    The ways: as drawn and straightened, with page modes 4 and 6; turned upright when
    tesseract finds the page turned; smaller (a scan drawn at 300 dpi from a 150 dpi
    picture reads better at 150); and as a black and white copy as the last try.
    """
    best: tuple[str, list[float]] = ("", [])

    def consider(picture, scale: float = 1.0) -> None:
        nonlocal best
        shown = picture if scale == 1.0 else _smaller(picture, scale)
        for mode in PAGE_MODES:
            candidate = _ocr(shown, dpi and round(dpi * scale), mode)
            if _score(candidate[1]) > _score(best[1]):
                best = candidate

    def versions(picture) -> list:
        straight = imageclean.straightened(picture)
        return [picture] if straight is picture else [picture, straight]

    pictures = versions(image)
    upright = pictures      # the page as it came, before anyone guessed that it is turned
    for picture in pictures:
        consider(picture)
    if has_osd and _mean(best[1]) < LOW_CONFIDENCE:
        degrees = _orientation(image, dpi)  # a turned page reads as noise
        if degrees:
            before = _score(best[1])
            turned = versions(turn_clockwise(image, degrees))
            for picture in turned:
                consider(picture)
            if _score(best[1]) > before:
                pictures = turned
    large = min(pictures[0].size) >= SHRINKABLE
    # large Arabic letters are often read badly, so a smaller copy can read better
    for scale in SMALLER if large else ():
        if _mean(best[1]) >= SHARP_CONFIDENCE:
            break
        for picture in pictures:
            consider(picture, scale)
    if _mean(best[1]) < GOOD_CONFIDENCE:
        # a shadow, a fold or speckle makes tesseract read noise: even the light out first.
        # Cleaning can erase the dots of small letters, so it must earn its place
        # The turn was guessed from a noise reading, so it can be wrong: the page as it came is cleaned too
        for picture in upright[-1:] + ([] if pictures is upright else pictures[-1:]):
            for copy in (imageclean.evened(picture), imageclean.flattened(picture), imageclean.cleaned(picture)):
                if copy is None or _mean(best[1]) >= GOOD_CONFIDENCE:
                    continue
                consider(copy)
                if large and _mean(best[1]) < GOOD_CONFIDENCE:
                    consider(copy, SMALLER[0])
    return best


def _apply(page: dict, text: str, confidence: float, suffix: str) -> None:
    text = clean_text(text)
    if suffix == ".docx":  # keep the typed text, add what the pictures say
        text = "\n".join(part for part in (page["text"], text) if part)
    page["text"] = text or page["text"]
    page["ocr_conf"] = confidence
    page["needs_ocr"] = False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Extract pages and OCR the ones that need it")
    parser.add_argument("file")
    parser.add_argument("--dpi", type=int, default=DEFAULT_DPI)
    parser.add_argument("--max-pages", type=int)
    args = parser.parse_args(argv)
    logging.basicConfig(format="%(levelname)s: %(message)s")
    try:
        pages = run_ocr_on_pages(args.file, extract_pages(args.file),
                                 dpi=args.dpi, max_pages=args.max_pages)
    except (OSError, ValueError, RuntimeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    for page in pages:
        print(f"--- page {page['page']} (needs_ocr={page['needs_ocr']}, "
              f"ocr_conf={page['ocr_conf']}) ---\n{page['text']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
