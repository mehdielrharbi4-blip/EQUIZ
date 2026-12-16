"""Validation and selection for the chapter question bank."""
from collections import defaultdict
from copy import deepcopy
import hashlib
import re
import unicodedata

from rest_framework.exceptions import ValidationError

from .catalog import QUESTION_TYPES, module_orientations
from .models import BankQuestion, Chapitre
from .quiz_rules import CHOICES, validate_choice_set

DIFFICULTIES = ("easy", "medium", "hard")
QUESTION_FIELDS = {"id", "stem", "choices", "correct", "explanations"}
ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")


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


def parse_questions(payload):
    if not isinstance(payload, dict) or set(payload) != {"version", "questions"}:
        raise ValueError("Le fichier doit contenir uniquement version et questions.")
    if type(payload["version"]) is not int or payload["version"] != 1:
        raise ValueError("Version de schéma attendue : 1.")
    rows = payload["questions"]
    if not isinstance(rows, list) or not 1 <= len(rows) <= 500:
        raise ValueError("Le fichier doit contenir entre 1 et 500 questions.")
    ids, stems, validated = set(), set(), []
    for index, row in enumerate(rows, 1):
        try:
            if not isinstance(row, dict) or set(row) != QUESTION_FIELDS:
                raise ValueError("champs attendus : id, stem, choices, correct, explanations")
            external_id = row["id"]
            if not isinstance(external_id, str) or not ID_PATTERN.fullmatch(external_id):
                raise ValueError("identifiant invalide")
            normalized_id = external_id.lower()
            data = question_fields(row)
            key = fingerprint(data["stem"])
            if normalized_id in ids or key in stems:
                raise ValueError("identifiant ou énoncé en double")
        except ValueError as error:
            raise ValueError(f"Question {index} : {error}.") from error
        ids.add(normalized_id)
        stems.add(key)
        validated.append({"external_id": normalized_id, "fingerprint": key, "content": data})
    return validated


def bank_candidates(module, config):
    chapters = Chapitre.objects.filter(
        module=module, date_archivage__isnull=True, pk__in=config["chapters"]
    )
    if chapters.count() != len(config["chapters"]):
        raise ValidationError({"message": "Un chapitre sélectionné est inaccessible."})
    orientations = config.get("orientations") or module_orientations(module)
    if not set(orientations) <= set(module_orientations(module)):
        raise ValidationError({"message": "Une orientation est désactivée pour ce module."})
    rows = BankQuestion.objects.filter(
        chapitre__in=chapters, archived_at__isnull=True,
        difficulty=config["difficulty"], orientation__in=orientations,
    ).select_related("chapitre").order_by("pk")
    unique = {}
    for row in rows:
        unique.setdefault(row.fingerprint, {
            **row.content, "difficulty": row.difficulty, "orientation": row.orientation,
            "bank_id": str(row.pk),
            "source": {"chapter": str(row.chapitre_id), "chapter_title": row.chapitre.titre},
        })
    return list(unique.values())


def select_questions(candidates, config, rng):
    shuffled = list(candidates)
    rng.shuffle(shuffled)
    by_orientation = defaultdict(list)
    for row in shuffled:
        by_orientation[row["orientation"]].append(row)
    requested = config.get("orientations", [])
    if any(not by_orientation[key] for key in requested) or len(shuffled) < config["count"]:
        return None
    selected = [by_orientation[key][0] for key in requested]
    used = {row["bank_id"] for row in selected}
    selected.extend([row for row in shuffled if row["bank_id"] not in used][:config["count"] - len(selected)])
    rng.shuffle(selected)
    return [shuffle_choices(row, rng) for row in selected]


def shuffle_choices(question, rng):
    result = deepcopy(question)
    letters = CHOICES[:len(question["choices"])]
    order = list(range(len(letters)))
    rng.shuffle(order)
    result["correct"] = [letters[j] for j, i in enumerate(order) if letters[i] in question["correct"]]
    for field in ("choices", "explanations"):
        result[field] = [question[field][i] for i in order]
    return result
