# backend/academics/rag/embeddings.py
"""Appels Ollama pour embeddings. Aucun appel réseau hors Ollama local."""
from __future__ import annotations
import os
import math
import json
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

EMBED_MODEL = os.environ.get("EQUIZ_EMBED_MODEL", "qwen3-embedding:0.6b")
OLLAMA_BASE = os.environ.get("EQUIZ_OLLAMA_URL", "http://127.0.0.1:11434")
EMBED_TIMEOUT = float(os.environ.get("EQUIZ_EMBED_TIMEOUT", "30"))
EMBED_BATCH = int(os.environ.get("EQUIZ_EMBED_BATCH", "32"))

class EmbeddingError(Exception):
    """Ollama injoignable ou réponse invalide pour les embeddings."""

def _normalize(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(value * value for value in vec))
    if norm == 0.0:
        return list(vec)
    return [value / norm for value in vec]

def _embed_request(payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    request = Request(
        f"{OLLAMA_BASE}/api/embed",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=EMBED_TIMEOUT) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, OSError, UnicodeDecodeError, ValueError) as exc:
        raise EmbeddingError("Ollama injoignable ou réponse non-JSON") from exc

def embed(texts: list[str]) -> list[list[float]]:
    if not isinstance(texts, list):
        raise TypeError("texts doit être une liste")
    if not texts:
        return []
    results: list[list[float]] = []
    for start in range(0, len(texts), EMBED_BATCH):
        batch = [str(t) for t in texts[start : start + EMBED_BATCH]]
        status, payload = _embed_request({"model": EMBED_MODEL, "input": batch})
        if status != 200:
            raise EmbeddingError(f"Ollama a retourné {status}")
        embeddings = payload.get("embeddings")
        if not isinstance(embeddings, list) or len(embeddings) != len(batch):
            raise EmbeddingError("Réponse Ollama malformée")
        for vec in embeddings:
            if not isinstance(vec, list) or not all(isinstance(x, (int, float)) for x in vec):
                raise EmbeddingError("Vecteur d'embedding invalide")
            results.append(_normalize(vec))
    return results
