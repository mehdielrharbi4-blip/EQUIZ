"""Operator smoke test against the configured model, using a local PDF without creating an attempt."""
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4
from django.core.management.base import BaseCommand, CommandError
from academics.catalog import QUESTION_TYPES, RESPONSE_FORMATS
from academics.document_views import extract
from academics.quiz_rules import COUNTS, DIFFICULTIES, difficulty_plan
from academics.rag_quiz import generate_quiz
from academics.rag_provider import GenerationError
from subprocess import SubprocessError


class Command(BaseCommand):
    help = "Générer et vérifier des QCM sur un PDF local, sans écrire en base."

    def add_arguments(self, parser):
        parser.add_argument("pdf", type=Path)
        parser.add_argument("--count", choices=COUNTS, type=int, default=5)
        parser.add_argument("--format", choices=RESPONSE_FORMATS, default="single")
        parser.add_argument("--difficulty", choices=DIFFICULTIES, default="easy")
        parser.add_argument("--orientations", nargs="+", choices=QUESTION_TYPES, default=["knowledge"])

    def handle(self, pdf, count, format, difficulty, orientations, **options):
        try:
            with pdf.open("rb") as file:
                raw = file.read(20 * 1024 * 1024 + 1)
            if len(raw) > 20 * 1024 * 1024:
                raise ValueError("PDF > 20 Mio")
            doc = SimpleNamespace(pk=uuid4(), pages=extract(raw))
            questions = generate_quiz([doc], {"response_format":format, "orientations":orientations},
                                      difficulty_plan(difficulty, count))
        except (OSError, ValueError, SubprocessError, GenerationError) as exc:
            raise CommandError(str(exc)) from exc
        for i, q in enumerate(questions, 1):
            self.stdout.write(f"\n{i}. {q['stem']}  [{q['difficulty']}, {q['orientation']}]")
            for letter, choice, explanation in zip("ABCD", q["choices"], q["explanations"]):
                self.stdout.write(f"  {letter}. {choice} | {explanation}")
            self.stdout.write(f"Réponse : {', '.join(q['correct'])}")
            self.stdout.write(f"Source : {pdf.name}, p. {q['source']['page']} | {q['source']['excerpt']}")

