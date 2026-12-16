"""Chapter-based practice configuration and immediate attempt allocation."""
import random

from django.db import transaction
from django.db.models import Count
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from accounts.permissions import IsStudentUser
from .catalog import QUESTION_TYPES, module_orientations
from .chapter_bank import DIFFICULTIES, bank_candidates, select_questions
from .models import BankQuestion, Chapitre
from .module_views import ModuleBase, visible_modules, missing


class QuizConfiguration(serializers.Serializer):
    response_format = serializers.ChoiceField(choices=("single",), default="single")
    module = serializers.UUIDField()
    chapters = serializers.ListField(child=serializers.UUIDField(), allow_empty=False, max_length=100)
    orientations = serializers.ListField(child=serializers.ChoiceField(choices=QUESTION_TYPES), default=list, max_length=8)
    difficulty = serializers.ChoiceField(choices=DIFFICULTIES)
    count = serializers.IntegerField(min_value=1, max_value=30)
    language = serializers.ChoiceField(choices=("fr",), default="fr")

    def validate(self, attrs):
        if not set(self.initial_data) <= set(self.fields):
            raise ValidationError({"message": "Paramètres de quiz inconnus."})
        for field in ("chapters", "orientations"):
            if len(set(attrs[field])) != len(attrs[field]):
                raise ValidationError({"message": "Une sélection apparaît plusieurs fois."})
        if len(attrs["orientations"]) > attrs["count"]:
            raise ValidationError({"message": "Le quiz doit avoir au moins une question par orientation sélectionnée."})
        return attrs


def stock_error(candidates, config):
    active = {row["orientation"] for row in candidates}
    missing_orientations = sorted(set(config.get("orientations", [])) - active)
    message = f"{config['count']} questions demandées, {len(candidates)} disponibles pour ces réglages."
    if missing_orientations:
        message += " Orientations sans question : " + ", ".join(missing_orientations) + "."
    return Response({"code": "INSUFFICIENT_STOCK", "message": message,
                     "available": len(candidates), "missing_orientations": missing_orientations}, status=409)


class QuizOptionsView(ModuleBase):
    permission_classes = [IsStudentUser]
    http_method_names = ["get", "head", "options"]

    def get(self, request, module_id):
        module = visible_modules(request.user).filter(pk=module_id).first()
        if module is None:
            return missing()
        chapters = Chapitre.objects.filter(module=module, date_archivage__isnull=True).order_by("date_creation", "id")
        orientations = module_orientations(module)
        counts = BankQuestion.objects.filter(chapitre__in=chapters, archived_at__isnull=True,
            orientation__in=orientations).values("chapitre_id").annotate(count=Count("pk"))
        stock = {row["chapitre_id"]: row["count"] for row in counts}
        return Response({"module": str(module.pk), "orientations": orientations, "chapters": [
            {"id": str(chapter.pk), "titre": chapter.titre, "count": stock.get(chapter.pk, 0)}
            for chapter in chapters
        ]})


class QuizValidateView(ModuleBase):
    permission_classes = [IsStudentUser]
    http_method_names = ["post", "options"]
    start_attempt = False

    @transaction.atomic
    def post(self, request):
        form = QuizConfiguration(data=request.data)
        form.is_valid(raise_exception=True)
        config = form.validated_data
        module = visible_modules(request.user).filter(pk=config["module"]).first()
        if module is None:
            return missing()
        candidates = bank_candidates(module, config)
        questions = select_questions(candidates, config, random.SystemRandom())
        if questions is None:
            return stock_error(candidates, config)
        if not self.start_attempt:
            return Response({"validated": True, "count": config["count"], "available": len(candidates)})
        from .attempt_service import issue_bank_attempt
        return Response(issue_bank_attempt(request.user, request.auth.session_id, module, config, questions), status=201)


class QuizStartView(QuizValidateView):
    start_attempt = True
