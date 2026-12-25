"""Free practice: a student configures a quiz and the local model writes it from the chapter index."""
from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers
from rest_framework.response import Response

from accounts.permissions import IsStudentUser
from .attempt_service import issue_practice_attempt
from .catalog import QUESTION_TYPES, module_orientations
from .models import Chapitre, Document, GenerationJob
from .module_views import ModuleBase, visible_modules, missing
from .rag import jobs

ACTIVE = (GenerationJob.STATUS_QUEUED, GenerationJob.STATUS_RUNNING)


class PracticeInput(serializers.Serializer):
    module = serializers.UUIDField()
    chapters = serializers.ListField(child=serializers.UUIDField(), allow_empty=False, max_length=30)
    orientations = serializers.ListField(
        child=serializers.ChoiceField(choices=QUESTION_TYPES), required=False, default=list, max_length=8)
    difficulty = serializers.ChoiceField(choices=("easy", "medium", "hard"))
    count = serializers.IntegerField(min_value=1, max_value=20)
    language = serializers.ChoiceField(choices=("fr", "en", "ar"), default="fr")


def public_job(job):
    """Never exposes drafts: they contain the correct answers."""
    error = job.error if job.error in ("", "LLM_UNAVAILABLE") else "GENERATION_FAILED"
    return {"id": str(job.pk), "status": job.status, "error": error or None,
            "progress": job.progress or {"requested": job.requested_count, "done": 0, "failed": 0}}


class PracticeGenerateView(ModuleBase):
    permission_classes = [IsStudentUser]

    def get(self, request):
        """The running or not yet opened quiz, so a reloaded page can resume it."""
        recent = GenerationJob.objects.filter(
            owner=request.user, created_at__gte=timezone.now() - timedelta(hours=1)).order_by("-created_at").first()
        if recent and (recent.status in ACTIVE or (recent.status == GenerationJob.STATUS_DONE and recent.drafts)):
            return Response({"job": public_job(recent)})
        return Response({"job": None})

    def post(self, request):
        serializer = PracticeInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        module = visible_modules(request.user).filter(pk=data["module"]).first()
        if module is None:
            return missing()
        wanted = set(data["chapters"])
        chapters = list(Chapitre.objects.filter(module=module, pk__in=wanted, date_archivage__isnull=True))
        if len(chapters) != len(wanted):
            return missing()
        indexed = set(Document.objects.filter(
            chapitre__in=chapters, extraction=Document.EXTRACTION_READY, date_archivage__isnull=True,
        ).values_list("chapitre_id", flat=True))
        if len(indexed) != len(chapters):
            return Response({"code": "NO_INDEXED_DOCUMENT",
                             "message": "Un chapitre choisi n’a pas encore de cours analysé."}, status=409)
        allowed = module_orientations(module)
        orientations = list(dict.fromkeys(data["orientations"])) or list(allowed)
        if not set(orientations) <= set(allowed):
            return Response({"code": "INVALID_INPUT", "message": "Orientation non autorisée pour ce module."}, status=400)
        try:
            result = jobs.create_job(
                owner=request.user, module=module, chapter=chapters[0], count=data["count"],
                difficulty=data["difficulty"], orientation=orientations[0], language=data["language"],
                practice={"chapters": [chapter.pk for chapter in chapters], "orientations": orientations})
        except PermissionError:
            return Response({"code": "GENERATION_BUSY", "message": "Une génération est déjà en cours."}, status=409)
        return Response(result, status=202)


class PracticeJobView(ModuleBase):
    permission_classes = [IsStudentUser]
    http_method_names = ["get", "head", "options"]

    def get(self, request, job_id):
        job = GenerationJob.objects.filter(pk=job_id, owner=request.user).first()
        return Response(public_job(job)) if job else missing()


class PracticeCancelView(ModuleBase):
    permission_classes = [IsStudentUser]
    http_method_names = ["post", "options"]

    def post(self, request, job_id):
        return Response({"ok": True}) if jobs.cancel_job(job_id, request.user) else missing()


class PracticeAttemptView(ModuleBase):
    permission_classes = [IsStudentUser]
    http_method_names = ["post", "options"]

    @transaction.atomic
    def post(self, request, job_id):
        job = GenerationJob.objects.select_for_update().filter(pk=job_id, owner=request.user).first()
        if job is None:
            return missing()
        module = visible_modules(request.user).filter(pk=job.module_id).first()
        if module is None:
            return missing()
        if job.status != GenerationJob.STATUS_DONE or not job.drafts:
            return Response({"code": "QUIZ_UNAVAILABLE", "message": "Ce quiz n’est pas disponible."}, status=409)
        documents = {str(doc.pk): doc for doc in Document.objects.filter(
            chapitre__module=module, date_archivage__isnull=True,
            chapitre__date_archivage__isnull=True).select_related("chapitre").defer("pages")}
        questions = []
        for draft in job.drafts:
            source = draft["source"]
            document = documents.get(source["document_id"])
            if document is None:
                continue
            questions.append({
                "stem": draft["stem"], "choices": draft["choices"], "correct": [draft["correct"]],
                "explanations": draft["explanations"], "difficulty": draft["difficulty"],
                "orientation": draft["orientation"],
                "source": {"document": str(document.pk), "name": document.nom,
                           "chapter": str(document.chapitre_id), "chapter_title": document.chapitre.titre,
                           "page": source["pages"][0], "excerpt": source["excerpt"]},
            })
        if not questions:
            return Response({"code": "QUIZ_UNAVAILABLE", "message": "Les cours utilisés ont été retirés."}, status=409)
        ticket = issue_practice_attempt(
            request.user, request.auth.session_id, module,
            {"source": "practice", "difficulty": job.difficulty, "language": job.language,
             "chapters": sorted({q["source"]["chapter"] for q in questions}),
             "documents": sorted({q["source"]["document"] for q in questions})}, questions)
        job.drafts = []
        job.save(update_fields=["drafts"])
        return Response(ticket, status=201)
