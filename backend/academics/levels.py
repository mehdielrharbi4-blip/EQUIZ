"""Niveau EMINES deduit de l'annee de diplomation (rentree en septembre)."""
from django.utils import timezone

LEVELS = {5: ("CPI", "1"), 4: ("CPI", "2"), 3: ("CI", "1"), 2: ("CI", "2"), 1: ("CI", "3")}


def academic_start(today=None):
    day = today or timezone.localdate()
    return day.year if day.month >= 9 else day.year - 1


def level_of(graduation, start=None):
    remaining = graduation - (academic_start() if start is None else start)
    if remaining <= 0:
        return ("Diplômé", "")
    return LEVELS.get(remaining, ("À venir", ""))
