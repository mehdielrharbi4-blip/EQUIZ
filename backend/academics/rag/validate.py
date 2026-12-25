# backend/academics/rag/validate.py
"""Validation d'un brouillon de question avant affichage au professeur."""
from __future__ import annotations
import hashlib
import unicodedata
from ..question_format import question_fields
from ..quiz_rules import validate_choice_set

def _fingerprint(stem: str) -> str:
    normalized = " ".join(unicodedata.normalize("NFKC", stem).casefold().split())
    return hashlib.sha256(normalized.encode()).hexdigest()

def _lexical_overlap(a: str, b: str) -> float:
    tokens_a = set(a.lower().split())
    tokens_b = set(b.lower().split())
    if not tokens_a or not tokens_b:
        return 0.0
    inter = tokens_a & tokens_b
    union = tokens_a | tokens_b
    return len(inter) / len(union) if union else 0.0

def validate_draft(raw: dict, *, chunk_text: str, existing_fingerprints: set[str]) -> dict:
    errors: list[str] = []
    flags: list[str] = []
    if not isinstance(raw, dict):
        return {"ok": False, "draft": None, "errors": ["Brouillon non conforme."], "flags": []}
    normalized_raw = dict(raw)
    if isinstance(normalized_raw.get("correct"), str):
        normalized_raw["correct"] = [normalized_raw["correct"]]
    try:
        validated = question_fields(normalized_raw)
    except ValueError as exc:
        errors.append(str(exc))
        return {"ok": False, "draft": None, "errors": errors, "flags": []}
    try:
        validate_choice_set(normalized_raw.get("correct"), "single", key=True)
    except ValueError as exc:
        errors.append(f"correct: {exc}")
        return {"ok": False, "draft": None, "errors": errors, "flags": []}
    correct_letter = validated["correct"][0] if validated["correct"] else ""
    correct_idx = "ABCD".find(correct_letter)
    correct_text = validated["choices"][correct_idx] if 0 <= correct_idx < 4 else ""
    support_text = f"{validated['stem']} {correct_text}"
    support_score = _lexical_overlap(support_text, chunk_text)
    if support_score < 0.05:
        flags.append("LOW_SUPPORT")
    stem_fp = _fingerprint(validated["stem"])
    if stem_fp in existing_fingerprints:
        flags.append("NEAR_DUPLICATE")
    draft = {
        "stem": validated["stem"], "choices": validated["choices"],
        "correct": validated["correct"][0], "explanations": validated["explanations"],
        "evidence": str(raw.get("evidence", "")).strip()[:600],
    }
    return {"ok": True, "draft": draft, "errors": errors, "flags": flags}
