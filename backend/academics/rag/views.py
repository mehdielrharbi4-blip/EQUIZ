# backend/academics/rag/views.py
"""Vues RAG : health, index, reindex, generate et jobs."""
from __future__ import annotations
from django.db.models import Count
from rest_framework import serializers
from rest_framework.response import Response
from accounts.permissions import IsTeacherUser
from ..catalog import QUESTION_TYPES, module_orientations
from ..document_views import chapter_for
from ..models import Document, GenerationJob
from ..module_views import ModuleBase, missing
from . import jobs

class GenerateInput(serializers.Serializer):
    count = serializers.IntegerField(min_value=1, max_value=20)
    difficulty = serializers.ChoiceField(choices=("easy", "medium", "hard"))
    orientation = serializers.ChoiceField(choices=QUESTION_TYPES)
    document_ids = serializers.ListField(child=serializers.UUIDField(), required=False, allow_empty=True)
    language = serializers.ChoiceField(choices=("fr", "en", "ar"), default="fr")
    instructions = serializers.CharField(max_length=300, required=False, default="", allow_blank=True)
    seed = serializers.IntegerField(required=False)

def jobs_module_health() -> dict:
    from .llm_client import health
    return health()

class RagHealthView(ModuleBase):
    permission_classes = [IsTeacherUser]
    def get(self, request):
        return Response(jobs_module_health())

class ChapterIndexView(ModuleBase):
    permission_classes = [IsTeacherUser]
    def get(self, request, module_id, chapter_id):
        chapter = chapter_for(request.user, module_id, chapter_id)
        if chapter is None:
            return missing()
        documents = Document.objects.filter(chapitre=chapter, date_archivage__isnull=True).annotate(chunk_count=Count("chunks")).order_by("date_creation")
        return Response({"documents": [
            {"id": str(doc.pk), "nom": doc.nom, "extraction": doc.extraction, "chunks": doc.chunk_count, "embed_model": ""}
            for doc in documents
        ]})

class ChapterReindexView(ModuleBase):
    permission_classes = [IsTeacherUser]
    def post(self, request, module_id, chapter_id):
        chapter = chapter_for(request.user, module_id, chapter_id)
        if chapter is None:
            return missing()
        document_id = request.data.get("document_id")
        if document_id:
            document_id = serializers.UUIDField().run_validation(document_id)
        from .ingest import reindex_chapter
        try:
            reindex_chapter(chapter, document_id=document_id)
        except ValueError as exc:
            return Response({"code": "INVALID_INPUT", "message": str(exc)}, status=400)
        return Response({"ok": True})

class ChapterGenerateView(ModuleBase):
    permission_classes = [IsTeacherUser]
    def post(self, request, module_id, chapter_id):
        chapter = chapter_for(request.user, module_id, chapter_id)
        if chapter is None:
            return missing()
        module = chapter.module
        serializer = GenerateInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if data["orientation"] not in module_orientations(module):
            return Response({"code": "INVALID_INPUT", "message": "Orientation non autorisée pour ce module."}, status=400)
        ready_docs = Document.objects.filter(chapitre=chapter, extraction=Document.EXTRACTION_READY, date_archivage__isnull=True)
        if not ready_docs.exists():
            docs = Document.objects.filter(chapitre=chapter, date_archivage__isnull=True).values("id", "nom", "extraction")
            return Response({"code": "NO_INDEXED_DOCUMENT", "message": "Aucun document READY.", "documents": list(docs)}, status=409)
        document_ids = [str(value) for value in data.get("document_ids", [])]
        if document_ids and ready_docs.filter(pk__in=document_ids).count() != len(set(document_ids)):
            return Response({"code": "INVALID_INPUT", "message": "Un document choisi n’est pas prêt."}, status=400)
        try:
            result = jobs.create_job(owner=request.user, module=module, chapter=chapter,
                count=data["count"], difficulty=data["difficulty"], orientation=data["orientation"],
                language=data["language"], instructions=data.get("instructions", ""),
                document_ids=document_ids or None, seed=data.get("seed"))
        except PermissionError:
            return Response({"code": "GENERATION_BUSY", "message": "Une génération est déjà en cours."}, status=409)
        except ValueError as exc:
            return Response({"code": "INVALID_INPUT", "message": str(exc)}, status=400)
        return Response(result, status=202)

class GenerationJobView(ModuleBase):
    permission_classes = [IsTeacherUser]
    def get(self, request, job_id):
        try:
            job = GenerationJob.objects.get(pk=job_id, owner=request.user)
        except GenerationJob.DoesNotExist:
            return missing()
        return Response(_job_payload(job))
    def post(self, request, job_id):
        return self.cancel(request, job_id)
    def cancel(self, request, job_id):
        if jobs.cancel_job(job_id, request.user):
            return Response({"ok": True})
        return missing()


def _job_payload(job: GenerationJob) -> dict:
    return {
        "id": str(job.pk), "status": job.status, "model": job.model,
        "progress": job.progress or {"requested": 0, "done": 0, "failed": 0},
        "drafts": job.drafts or [], "warnings": job.warnings or [],
        "error": job.error or None,
    }
