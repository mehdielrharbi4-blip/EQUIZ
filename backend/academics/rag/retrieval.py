# backend/academics/rag/retrieval.py
"""Retrouver les chunks les plus pertinents : hybride cosinus + BM25 + MMR."""
from __future__ import annotations
import numpy as np
from .bm25 import BM25

def _cosine(a: np.ndarray, b: np.ndarray) -> float:
    na = float(np.linalg.norm(a))
    nb = float(np.linalg.norm(b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return float(np.dot(a, b) / (na * nb))

def _mmr_select(scores: np.ndarray, embeddings: np.ndarray, k: int, mmr_lambda: float) -> list[int]:
    n = len(scores)
    if n == 0 or k == 0:
        return []
    selected: list[int] = []
    remaining = set(range(n))
    for _ in range(min(k, n)):
        best_idx = -1
        best_score = -float("inf")
        for idx in remaining:
            relevance = float(scores[idx])
            if not selected:
                diversity = 1.0
            else:
                sims = [_cosine(embeddings[idx], embeddings[s]) for s in selected]
                diversity = 1.0 - max(sims) if sims else 1.0
            mmr = mmr_lambda * relevance + (1.0 - mmr_lambda) * diversity
            if mmr > best_score:
                best_score = mmr
                best_idx = idx
        if best_idx == -1:
            break
        selected.append(best_idx)
        remaining.remove(best_idx)
    return selected

def select_chunks(query: str, chunks: list[dict], embeddings: list[list[float]],
                  query_embedding: list[float], k: int, mmr_lambda: float = 0.7) -> list[int]:
    if not chunks or k <= 0:
        return []
    n = len(chunks)
    emb = np.asarray(embeddings, dtype=np.float32)
    q_emb = np.asarray(query_embedding, dtype=np.float32)
    cos_scores = np.array([_cosine(emb[i], q_emb) for i in range(n)], dtype=np.float32)
    texts = [c.get("text", "") for c in chunks]
    bm25 = BM25(texts)
    bm25_scores = np.asarray(bm25.scores(query), dtype=np.float32)
    bm25_max = float(bm25_scores.max()) if len(bm25_scores) else 0.0
    if bm25_max > 0:
        bm25_scores = bm25_scores / bm25_max
    combined = 0.6 * cos_scores + 0.4 * bm25_scores
    return _mmr_select(combined, emb, k=k, mmr_lambda=mmr_lambda)
