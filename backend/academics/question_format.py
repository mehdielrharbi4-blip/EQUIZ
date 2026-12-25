"""Validation and shuffling of four-choice questions (manual, JSON and AI sources)."""
from copy import deepcopy
import hashlib
import unicodedata

from .quiz_rules import CHOICES, validate_choice_set

DIFFICULTIES = ("easy", "medium", "hard")


def fingerprint(stem):
    normalized = " ".join(unicodedata.normalize("NFKC", stem).casefold().split())
    return hashlib.sha256(normalized.encode()).hexdigest()


def string(value, limit):
    if not isinstance(value, str) or not value.strip() or len(value) > limit or "\x00" in value:
        raise ValueError(f"texte obligatoire, {limit} caractères maximum")
    return value.strip()


def question_fields(raw, fmt="single"):
    stem = string(raw.get("stem"), 4000)
    choices = raw.get("choices")
    explanations = raw.get("explanations")
    if not isinstance(choices, list) or len(choices) != 4:
        raise ValueError("choices doit contenir quatre textes")
    choices = [string(choice, 2000) for choice in choices]
    if len({fingerprint(choice) for choice in choices}) != 4:
        raise ValueError("les propositions doivent être différentes")
    if not isinstance(explanations, list) or len(explanations) != 4:
        raise ValueError("explanations doit contenir quatre textes")
    explanations = [string(explanation, 4000) for explanation in explanations]
    correct = raw.get("correct")
    try:
        validate_choice_set(correct, fmt, key=True)
    except ValueError as error:
        raise ValueError("correct doit contenir une seule lettre entre A et D") from error
    return {"stem": stem, "choices": choices, "correct": correct, "explanations": explanations}


def shuffle_choices(question, rng):
    result = deepcopy(question)
    letters = CHOICES[:len(question["choices"])]
    order = list(range(len(letters)))
    rng.shuffle(order)
    result["correct"] = [letters[j] for j, i in enumerate(order) if letters[i] in question["correct"]]
    for field in ("choices", "explanations"):
        result[field] = [question[field][i] for i in order]
    return result
