"""Teacher question bank API. Imports commit the whole batch or nothing."""
import json
from pathlib import Path

from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import serializers
from rest_framework.parsers import JSONParser, MultiPartParser
from rest_framework.response import Response

from accounts.permissions import IsTeacherUser
from .catalog import QUESTION_TYPES, module_orientations
from .chapter_bank import DIFFICULTIES, fingerprint, parse_questions, question_fields
from .document_views import chapter_for
from .models import BankImport, BankQuestion
from .module_views import ModuleBase, locked_active_teacher, missing, page_data
from .views import StrictInput


class Declaration(StrictInput):
    expected_count = serializers.IntegerField(min_value=1, max_value=500)
    difficulty = serializers.ChoiceField(choices=DIFFICULTIES)
    orientation = serializers.ChoiceField(choices=QUESTION_TYPES)
    description = serializers.CharField(max_length=4000)


def error(message, status=400, code="INVALID_BANK"):
    return Response({"code": code, "message": message}, status=status)


def unique_json(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError(f"Clé JSON répétée : {name}.")
        result[name] = value
    return result


def question_data(row):
    return {"id": str(row.pk), "external_id": row.external_id, "batch": row.batch_id,
            "difficulty": row.difficulty, "orientation": row.orientation, **row.content}


class ChapterBankView(ModuleBase):
    permission_classes = [IsTeacherUser]
    parser_classes = [MultiPartParser, JSONParser]
    http_method_names = ["get", "post", "head", "options"]

    def get(self, request, module_id, chapter_id):
        chapter = chapter_for(request.user, module_id, chapter_id)
        if chapter is None:
            return missing()
        stock = chapter.bank_questions.filter(archived_at__isnull=True)
        for name in ("difficulty", "orientation"):
            if request.query_params.get(name):
                stock = stock.filter(**{name: request.query_params[name]})
        result = page_data(request, stock.order_by("pk"), question_data)
        result["total"] = stock.count()
        if result["page"] == 1:
            batches = chapter.bank_imports.annotate(
                available=Count("questions", filter=Q(questions__archived_at__isnull=True))
            ).order_by("-created_at", "-pk")
            result["batches"] = list(batches.values("id", "created_at", "expected_count",
                "difficulty", "orientation", "description", "available")[:50])
        return Response(result)

    def post(self, request, module_id, chapter_id):
        if not chapter_for(request.user, module_id, chapter_id):
            return missing()
        fields = set(Declaration().fields)
        is_file = bool(request.FILES)
        field = "file" if is_file else "question"
        if set(request.data) != fields | {field} or (is_file and len(request.FILES.getlist(field)) != 1):
            return error("Fournissez une déclaration et un fichier JSON ou une question.")
        declaration = Declaration(data={key: request.data[key] for key in fields})
        declaration.is_valid(raise_exception=True)
        data = declaration.validated_data
        try:
            if is_file:
                upload = request.FILES["file"]
                if Path(upload.name).suffix.lower() != ".json":
                    return error("Convertissez le fichier en JSON avant l’import.", 415, "CONVERT_FILE")
                if upload.size > 4 * 1024 * 1024:
                    return error("Le fichier JSON dépasse 4 Mio.", 413)
                payload = json.loads(upload.read().decode("utf-8-sig"), object_pairs_hook=unique_json)
            else:
                payload = {"version": 1, "questions": [request.data["question"]]}
            questions = parse_questions(payload)
        except (ValueError, RecursionError) as exc:
            return error(str(exc))
        if len(questions) != data["expected_count"]:
            return error(f"Nombre déclaré : {data['expected_count']}. Nombre trouvé : {len(questions)}.")
        try:
            with transaction.atomic():
                teacher = locked_active_teacher(request.user)
                chapter = chapter_for(teacher, module_id, chapter_id, lock=True) if teacher else None
                if chapter is None:
                    return missing()
                if data["orientation"] not in module_orientations(chapter.module):
                    return error("Cette orientation est désactivée pour ce module.")
                ids = {row["external_id"] for row in questions}
                stems = {row["fingerprint"] for row in questions}
                duplicates = chapter.bank_questions.filter(
                    Q(external_id__in=ids) | Q(archived_at__isnull=True, fingerprint__in=stems)
                )
                if duplicates.exists():
                    existing = ", ".join(duplicates.values_list("external_id", flat=True)[:12])
                    return error(f"Identifiant ou énoncé déjà présent : {existing}.", 409)
                batch = BankImport.objects.create(chapitre=chapter, author=teacher, **data)
                BankQuestion.objects.bulk_create([
                    BankQuestion(chapitre=chapter, batch=batch, difficulty=batch.difficulty,
                                 orientation=batch.orientation, **row) for row in questions
                ])
                return Response({"imported": len(questions), "batch": batch.pk}, status=201)
        except IntegrityError:
            return error("Conflit avec une autre modification de la banque.", 409)


class BankQuestionView(ModuleBase):
    permission_classes = [IsTeacherUser]
    http_method_names = ["patch", "delete", "options"]

    def target(self, request, module_id, chapter_id, question_id):
        teacher = locked_active_teacher(request.user)
        chapter = chapter_for(teacher, module_id, chapter_id, lock=True) if teacher else None
        return chapter.bank_questions.filter(pk=question_id, archived_at__isnull=True).first() if chapter else None

    def patch(self, request, module_id, chapter_id, question_id):
        try:
            with transaction.atomic():
                row = self.target(request, module_id, chapter_id, question_id)
                if row is None:
                    return missing()
                fields = {"stem", "choices", "correct", "explanations"}
                if not isinstance(request.data, dict) or set(request.data) != fields:
                    return error("Champs attendus : stem, choices, correct, explanations.")
                try:
                    row.content = question_fields(request.data)
                except ValueError as exc:
                    return error(str(exc))
                row.fingerprint = fingerprint(row.content["stem"])
                row.save(update_fields=["content", "fingerprint"])
                return Response(question_data(row))
        except IntegrityError:
            return error("Une question active possède déjà cet énoncé.", 409)

    @transaction.atomic
    def delete(self, request, module_id, chapter_id, question_id):
        row = self.target(request, module_id, chapter_id, question_id)
        if row is None:
            return missing()
        row.archived_at = timezone.now()
        row.save(update_fields=["archived_at"])
        return Response(status=204)
