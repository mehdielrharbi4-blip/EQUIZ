"""Chapters a student can train on: ready means at least one analysed course."""
from rest_framework.response import Response

from accounts.permissions import IsStudentUser
from .catalog import module_orientations
from .models import Chapitre, Document
from .module_views import ModuleBase, visible_modules, missing


class QuizOptionsView(ModuleBase):
    permission_classes = [IsStudentUser]
    http_method_names = ["get", "head", "options"]

    def get(self, request, module_id):
        module = visible_modules(request.user).filter(pk=module_id).first()
        if module is None:
            return missing()
        chapters = Chapitre.objects.filter(module=module, date_archivage__isnull=True).order_by("date_creation", "id")
        indexed = set(Document.objects.filter(
            chapitre__in=chapters, extraction=Document.EXTRACTION_READY, date_archivage__isnull=True,
        ).values_list("chapitre_id", flat=True))
        return Response({"module": str(module.pk), "orientations": module_orientations(module), "chapters": [
            {"id": str(chapter.pk), "titre": chapter.titre, "ready": chapter.pk in indexed}
            for chapter in chapters
        ]})
