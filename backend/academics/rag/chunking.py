# backend/academics/rag/chunking.py
"""Découpage des pages en chunks. Fonction pure, déterministe."""
from __future__ import annotations
import hashlib
import re

def _split_sentences(text: str) -> list[str]:
    parts = re.split(
        r"(?<=[.!?؟])\s+(?=[A-ZÀ-ÿ\u0600-\u06FF0-9])|(?<=\S)\n(?=\S)",
        text,
    )
    return [s.strip() for s in parts if s.strip()]

def _make_chunk(idx: int, page_start: int, page_end: int, text: str) -> dict:
    text_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return {
        "idx": idx, "page_start": page_start, "page_end": page_end,
        "text": text, "text_hash": text_hash,
    }

def chunk_pages(pages: list[dict], target_chars: int = 800, overlap: int = 120) -> list[dict]:
    if target_chars <= 0:
        raise ValueError("target_chars doit être > 0")
    if overlap < 0:
        raise ValueError("overlap doit être >= 0")
    if overlap >= target_chars:
        raise ValueError("overlap doit être < target_chars")
    sentences: list[dict] = []
    for p in pages:
        page_num = p["page"]
        text = p.get("text", "")
        paragraphs = re.split(r"\n\s*\n|\n", text)
        for para in paragraphs:
            para = para.strip()
            if not para:
                continue
            for sent in _split_sentences(para):
                sentences.append({"text": sent, "page": page_num})
    if not sentences:
        return []
    chunks: list[dict] = []
    idx = 0
    current_parts: list[dict] = []
    current_len = 0
    def _finalize() -> None:
        nonlocal idx, current_parts, current_len
        if not current_parts:
            return
        chunk_text = " ".join(part["text"] for part in current_parts)
        page_start = current_parts[0]["page"]
        page_end = current_parts[-1]["page"]
        chunks.append(_make_chunk(idx, page_start, page_end, chunk_text))
        idx += 1
        words = chunk_text.split()
        overlap_words: list[str] = []
        overlap_len = 0
        for w in reversed(words):
            added = len(w) + (1 if overlap_words else 0)
            if overlap_len + added > overlap:
                break
            overlap_words.insert(0, w)
            overlap_len += added
        if overlap_words:
            overlap_text = " ".join(overlap_words)
            current_parts = [{"text": overlap_text, "page": page_end}]
            current_len = len(overlap_text)
        else:
            current_parts = []
            current_len = 0
    for sent in sentences:
        sent_text = sent["text"]
        sent_len = len(sent_text)
        if sent_len > target_chars:
            _finalize()
            words = sent_text.split()
            for word in words:
                added = len(word) + (1 if current_parts else 0)
                if current_len + added > target_chars and current_parts:
                    _finalize()
                current_parts.append({"text": word, "page": sent["page"]})
                current_len += added
            continue
        added = sent_len + (1 if current_parts else 0)
        if current_len + added > target_chars and current_parts:
            _finalize()
        current_parts.append({"text": sent_text, "page": sent["page"]})
        current_len += added
    _finalize()
    return chunks
