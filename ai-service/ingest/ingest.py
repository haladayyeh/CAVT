"""Load sample data into Postgres: documents + chunks + embeddings. AI team owns this file.

Usage:  python -m ingest.ingest data/sample/documents.jsonl
Each line follows docs/data-format.md. A record has either "text" or "file" (PDF, relative to the jsonl).

TODO (AI team): better chunking, DOCX support, OCR image cleanup (OpenCV), language detection.
"""
import json
import sys
from pathlib import Path

import psycopg

from app import config, embeddings

CHUNK_CHARS, OVERLAP = 1000, 150
DOC_COLUMNS = ["id", "source", "external_ref", "title", "lang", "department", "folder_path", "doc_type",
               "status", "version_group", "version_label", "supersedes_id", "doc_date", "classification_level",
               "classification", "allowed_roles", "owner", "tags", "uploaded_by", "correspondent", "direction",
               "reply_status", "due_date", "file_path"]


def pdf_pages(path: Path) -> list[tuple[int, str, float | None]]:
    """(page, text, ocr_confidence). Born-digital pages -> confidence None; scanned pages -> OCR."""
    import fitz  # PyMuPDF
    pages = []
    for i, page in enumerate(fitz.open(path), start=1):
        text = page.get_text().strip()
        if len(text) > 30:
            pages.append((i, text, None))
        else:
            pages.append((i, *ocr_page(page)))
    return pages


def ocr_page(page) -> tuple[str, float]:
    import io
    import pytesseract
    from PIL import Image
    img = Image.open(io.BytesIO(page.get_pixmap(dpi=300).tobytes("png")))
    data = pytesseract.image_to_data(img, lang="ara+eng", output_type=pytesseract.Output.DICT)
    words = [(w, float(c)) for w, c in zip(data["text"], data["conf"]) if w.strip() and float(c) >= 0]
    conf = sum(c for _, c in words) / len(words) / 100 if words else 0.0
    return " ".join(w for w, _ in words), round(conf, 3)


def chunk(text: str) -> list[str]:
    out, i = [], 0
    while i < len(text):
        out.append(text[i:i + CHUNK_CHARS])
        i += CHUNK_CHARS - OVERLAP
    return out


def main(jsonl: str):
    base = Path(jsonl).parent
    records = [json.loads(line) for line in Path(jsonl).read_text(encoding="utf-8").splitlines() if line.strip()]
    with psycopg.connect(config.DATABASE_URL) as conn:
        for rec in records:
            pages = pdf_pages(base / rec["file"]) if rec.get("file") else [(1, rec["text"], None)]
            confs = [c for _, _, c in pages if c is not None]
            cols = [c for c in DOC_COLUMNS if c in rec]
            conn.execute(
                f"INSERT INTO documents ({', '.join(cols)}, ocr_confidence) VALUES ({', '.join(['%s'] * len(cols))}, %s) "
                "ON CONFLICT (id) DO NOTHING",
                [rec[c] for c in cols] + [min(confs) if confs else None])

            pieces = [(p, t, c) for p, text, c in pages for t in chunk(text)]
            vectors = embeddings.embed([t for _, t, _ in pieces])
            for idx, ((page, text, conf), vec) in enumerate(zip(pieces, vectors)):
                conn.execute(
                    "INSERT INTO chunks (document_id, chunk_index, page, text, lang, ocr_confidence, embedding) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s::vector)",
                    [rec["id"], idx, page, text, rec.get("lang"), conf, str(vec)])
            print(f"ok  {rec['title']}  ({len(pieces)} chunks)")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "data/sample/documents.jsonl")
