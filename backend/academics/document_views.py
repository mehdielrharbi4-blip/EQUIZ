import hashlib
import json
import subprocess
import sys
from pathlib import Path
from django.db import transaction
from django.http import FileResponse
from django.utils import timezone
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from accounts.permissions import IsTeacherUser, IsStudentUser
from .models import Chapitre, Document
from .module_views import ModuleBase, visible_modules, locked_active_teacher, page_data, missing
from . import document_storage as storage


def chapter_for(user, module_id, chapter_id, lock=False):
    modules = visible_modules(user)
    if lock:
        modules = modules.select_for_update(of=("self",))
    module = modules.filter(pk=module_id).first()
    if module is None:
        return None
    chapters = Chapitre.objects.filter(module=module, pk=chapter_id, date_archivage__isnull=True)
    if lock:
        chapters = chapters.select_for_update()
    return chapters.first()


def metadata(doc):
    return {"id": str(doc.pk), "nom": doc.nom, "taille": doc.taille, "extraction": doc.extraction}


def extract(data):
    result = subprocess.run([sys.executable, str(Path(__file__).with_name("pdf_extract.py"))],
                            input=data, capture_output=True, timeout=35, check=True)
    pages = json.loads(result.stdout)
    if not isinstance(pages, list) or not 0 < len(pages) <= 250 or not all(isinstance(p, str) for p in pages):
        raise ValueError("Invalid extraction")
    return pages


def unavailable():
    return Response({"code": "STORAGE_UNAVAILABLE"}, status=503)


class DocumentsView(ModuleBase):
    http_method_names = ["get", "head", "options"]

    def get(self, request, module_id, chapter_id):
        chapter = chapter_for(request.user, module_id, chapter_id)
        if chapter is None:
            return missing()
        rows = Document.objects.filter(chapitre=chapter, date_archivage__isnull=True).defer("pages").order_by("date_creation", "id")
        return Response(page_data(request, rows, metadata))


class TeacherDocumentsView(DocumentsView):
    permission_classes = [IsTeacherUser]
    parser_classes = [MultiPartParser]
    http_method_names = ["get", "post", "head", "options"]

    def post(self, request, module_id, chapter_id):
        if chapter_for(request.user, module_id, chapter_id) is None:
            return missing()
        if set(request.data.keys()) != {"file"} or len(request.FILES.getlist("file")) != 1:
            return Response({"code": "INVALID_PDF"}, status=400)
        file = request.FILES["file"]
        name = Path(file.name).name
        if not name.lower().endswith(".pdf") or len(name) > 180 or not 0 < file.size <= storage.MAX_BYTES:
            return Response({"code": "INVALID_PDF"}, status=400)
        data = file.read(storage.MAX_BYTES + 1)
        if len(data) != file.size or not data.startswith(b"%PDF-"):
            return Response({"code": "INVALID_PDF"}, status=400)
        try:
            pages = extract(data)
        except (ValueError, OSError, subprocess.SubprocessError):
            return Response({"code": "PDF_UNREADABLE"}, status=400)
        state = "PRET" if all(pages) else "PARTIEL" if any(pages) else "SCAN"
        try:
            with transaction.atomic():
                teacher = locked_active_teacher(request.user)
                chapter = chapter_for(teacher, module_id, chapter_id, lock=True) if teacher else None
                if chapter is None:
                    return missing()
                doc = Document.objects.create(chapitre=chapter, nom=name, taille=len(data), empreinte=hashlib.sha256(data).hexdigest(), pages=pages, extraction=state)
                storage.upload(doc.pk, data)
                return Response(metadata(doc), status=201)
        except storage.StorageError:
            return unavailable()


class StudentDocumentsView(DocumentsView):
    permission_classes = [IsStudentUser]


class DocumentFileView(ModuleBase):
    http_method_names = ["get", "head", "options"]

    def get(self, request, module_id, chapter_id, document_id):
        from io import BytesIO
        chapter = chapter_for(request.user, module_id, chapter_id)
        if chapter is None:
            return missing()
        doc = Document.objects.filter(pk=document_id, chapitre=chapter, date_archivage__isnull=True).defer("pages").first()
        if doc is None:
            return missing()
        try:
            data = storage.download(doc.pk)
        except storage.StorageError:
            return unavailable()
        if len(data) != doc.taille or hashlib.sha256(data).hexdigest() != doc.empreinte:
            return unavailable()
        response = FileResponse(BytesIO(data), as_attachment=True, filename=doc.nom, content_type="application/pdf")
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response


class TeacherDocumentFileView(DocumentFileView):
    permission_classes = [IsTeacherUser]


class StudentDocumentFileView(DocumentFileView):
    permission_classes = [IsStudentUser]


class TeacherDocumentArchiveView(ModuleBase):
    permission_classes = [IsTeacherUser]
    http_method_names = ["delete", "options"]

    def delete(self, request, module_id, chapter_id, document_id):
        with transaction.atomic():
            teacher = locked_active_teacher(request.user)
            chapter = chapter_for(teacher, module_id, chapter_id, lock=True) if teacher else None
            if chapter is None:
                return missing()
            doc = Document.objects.select_for_update().filter(pk=document_id, chapitre=chapter, date_archivage__isnull=True).defer("pages").first()
            if doc is None:
                return missing()
            doc.date_archivage = timezone.now()
            doc.save(update_fields=["date_archivage"])
        return Response(status=204)
