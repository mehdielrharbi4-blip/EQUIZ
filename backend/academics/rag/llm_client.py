# backend/academics/rag/llm_client.py
"""Client LLM Ollama : health, chat_json, embed."""
from __future__ import annotations
import json
import os
import re
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

LLM_MODEL = os.environ.get("EQUIZ_LLM_MODEL", "qwen3.5:4b")
LLM_FALLBACK = os.environ.get("EQUIZ_LLM_FALLBACK_MODEL", "")
EMBED_MODEL = os.environ.get("EQUIZ_EMBED_MODEL", "qwen3-embedding:0.6b")
OLLAMA_BASE = os.environ.get("EQUIZ_OLLAMA_URL", "http://127.0.0.1:11434")
CHAT_TIMEOUT = float(os.environ.get("EQUIZ_CHAT_TIMEOUT", "60"))

class LLMUnavailable(Exception):
    """Ollama injoignable ou modèle absent."""

class LLMInvalidJSON(Exception):
    """Le LLM n'a pas produit de JSON conforme au schéma."""

def _get_json(path: str, timeout: float) -> tuple[int, dict[str, Any]]:
    try:
        with urlopen(Request(path, method="GET"), timeout=timeout) as response:
            status = response.status
            body = response.read()
    except (HTTPError, URLError, OSError) as exc:
        raise LLMUnavailable("Ollama injoignable") from exc
    try:
        payload = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise LLMInvalidJSON("Réponse Ollama non-JSON") from exc
    if not isinstance(payload, dict):
        raise LLMInvalidJSON("Réponse Ollama malformée")
    return status, payload

def _models_present() -> bool:
    try:
        status, payload = _get_json(f"{OLLAMA_BASE}/api/tags", 5)
    except (LLMUnavailable, LLMInvalidJSON):
        return False
    if status != 200:
        return False
    names = {m.get("name", "") for m in payload.get("models", []) if isinstance(m, dict)}
    return all((name if ":" in name else f"{name}:latest") in names for name in (LLM_MODEL, EMBED_MODEL))

def health() -> dict:
    try:
        status, _ = _get_json(f"{OLLAMA_BASE}/api/tags", 5)
        ollama_ok = status == 200
    except (LLMUnavailable, LLMInvalidJSON):
        ollama_ok = False
    return {
        "ollama": ollama_ok,
        "llm_model": LLM_MODEL,
        "embed_model": EMBED_MODEL,
        "models_present": _models_present() if ollama_ok else False,
    }

def _strip_think_tags(text: str) -> str:
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL | re.IGNORECASE)
    return text.strip()

def _extract_json_object(text: str) -> dict:
    text = _strip_think_tags(text)
    try:
        return json.loads(text)
    except ValueError:
        pass
    start = text.find("{")
    if start == -1:
        raise LLMInvalidJSON("Aucun objet JSON trouvé")
    depth = 0
    in_string = False
    escape = False
    for i in range(start, len(text)):
        ch = text[i]
        if escape:
            escape = False
            continue
        if ch == "\\":
            escape = True
            continue
        if ch == '"':
            in_string = not in_string
            continue
        if in_string:
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(text[start : i + 1])
                except ValueError as exc:
                    raise LLMInvalidJSON("JSON malformé") from exc
    raise LLMInvalidJSON("Objet JSON non terminé")

def chat_json(messages: list[dict], schema: dict, *, model: str, seed: int, temperature: float = 0.3,
              num_ctx: int = 4096, num_predict: int = 600, timeout: float | None = None) -> dict:
    payload = {
        "model": model, "stream": False, "think": False, "keep_alive": "30m",
        "format": schema,
        "options": {"temperature": temperature, "seed": seed, "num_ctx": num_ctx, "num_predict": num_predict},
        "messages": messages,
    }
    try:
        request = Request(
            f"{OLLAMA_BASE}/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=timeout or CHAT_TIMEOUT) as response:
            status = response.status
            raw_body = response.read()
    except (HTTPError, URLError, OSError) as exc:
        raise LLMUnavailable("Ollama injoignable") from exc
    if status != 200:
        raise LLMUnavailable(f"Ollama a retourné {status}")
    try:
        data = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise LLMInvalidJSON("Réponse Ollama non-JSON") from exc
    content = (data.get("message") or {}).get("content", "")
    if not isinstance(content, str) or not content.strip():
        raise LLMInvalidJSON("Contenu vide")
    try:
        return json.loads(content)
    except ValueError:
        return _extract_json_object(content)

def chat_json_with_fallback(messages: list[dict], schema: dict, *, seed: int, temperature: float = 0.3) -> dict:
    try:
        return chat_json(messages, schema, model=LLM_MODEL, seed=seed, temperature=temperature)
    except LLMUnavailable:
        if not LLM_FALLBACK:
            raise
        return chat_json(messages, schema, model=LLM_FALLBACK, seed=seed, temperature=temperature)
