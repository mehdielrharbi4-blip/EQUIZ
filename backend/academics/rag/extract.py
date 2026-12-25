# backend/academics/rag/extract.py
"""Extraction de texte PDF via pypdf. Fonction pure (pas d'E/S disque)."""
from __future__ import annotations
from io import BytesIO
from pypdf import PdfReader
from pypdf.errors import PdfReadError

class ExtractionError(Exception):
    """Levé lorsque le PDF est illisible, corrompu ou protégé."""

def extract_pages(pdf_bytes: bytes) -> list[dict]:
    if not isinstance(pdf_bytes, (bytes, bytearray)):
        raise ExtractionError("Entrée non binaire")
    if not pdf_bytes:
        raise ExtractionError("Flux PDF vide")
    try:
        reader = PdfReader(BytesIO(pdf_bytes))
    except PdfReadError as exc:
        raise ExtractionError("PDF illisible ou corrompu") from exc
    except Exception as exc:
        raise ExtractionError("PDF illisible") from exc
    if reader.is_encrypted:
        raise ExtractionError("PDF protégé par mot de passe")
    pages: list[dict] = []
    for i, page in enumerate(reader.pages):
        try:
            text = page.extract_text() or ""
        except Exception as exc:
            raise ExtractionError(f"Page {i + 1} illisible") from exc
        pages.append({"page": i + 1, "text": text})
    return pages

def clean_pages(pages: list[dict]) -> list[dict]:
    if not pages:
        return []
    normalized: list[dict] = []
    for p in pages:
        text = p.get("text", "")
        text = _normalize_text(text)
        normalized.append({"page": p["page"], "text": text})
    return _remove_repeated_lines(normalized)

def _normalize_text(text: str) -> str:
    import unicodedata, re
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    lines = text.split("\n")
    lines = [line.strip() for line in lines]
    return "\n".join(lines)

def _remove_repeated_lines(pages: list[dict]) -> list[dict]:
    line_counts: dict[str, int] = {}
    non_empty_pages = 0
    for p in pages:
        lines = p["text"].split("\n")
        page_has_content = False
        for line in lines:
            stripped = line.strip()
            if stripped:
                page_has_content = True
                line_counts[stripped] = line_counts.get(stripped, 0) + 1
        if page_has_content:
            non_empty_pages += 1
    if non_empty_pages == 0:
        return pages
    threshold = non_empty_pages * 0.5
    # A single-page document must not lose all its content. Only lines that
    # genuinely repeat across pages are considered headers/footers.
    banned = {line for line, count in line_counts.items() if count > 1 and count > threshold}
    result: list[dict] = []
    for p in pages:
        lines = p["text"].split("\n")
        filtered = [line for line in lines if line.strip() not in banned]
        result.append({"page": p["page"], "text": "\n".join(filtered)})
    return result

def has_text(pages: list[dict], min_chars: int = 200) -> bool:
    total = 0
    for p in pages:
        text = p.get("text", "")
        total += sum(1 for c in text if not c.isspace())
    return total >= min_chars
