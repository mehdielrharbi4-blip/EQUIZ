import hashlib
import subprocess
from pathlib import Path
from django.db import transaction
from django.db.models import BooleanField, Case, Value, When
from django.http import FileResponse
from django.utils import timezone
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from accounts.permissions import IsTeacherUser, IsStudentUser
from .models import Chapitre, Document, FastAssignment
from .module_views import ModuleBase, visible_modules, locked_active_teacher, page_data, missing
from . import document_storage as storage
from .course_status import attach_teacher_status, document_status
from .extraction_service import call_parser, ExtractionError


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
    return {"id": str(doc.pk), "nom": doc.nom, "taille": doc.taille, "extraction": doc.extraction,
            "extraction_pending": bool(getattr(doc, 'extraction_pending', False)),
            "extraction_failed": bool(getattr(doc, 'extraction_failed', False))}


def with_extraction_status(rows):
    return rows.annotate(extraction_pending=Case(
        When(extraction='PARTIEL', pages=[], then=Value(True)),
        default=Value(False), output_field=BooleanField()), extraction_failed=Case(
        When(extraction='PARTIEL', pages=[""], then=Value(True)),
        default=Value(False), output_field=BooleanField()))


def extract(data):
    return call_parser(data)['pages']


def unavailable():
    return Response({"code": "STORAGE_UNAVAILABLE"}, status=503)


class DocumentsView(ModuleBase):
    http_method_names = ["get", "head", "options"]

    def get(self, request, module_id, chapter_id):
        chapter = chapter_for(request.user, module_id, chapter_id)
        if chapter is None:
            return missing()
        rows = with_extraction_status(Document.objects.filter(chapitre=chapter, date_archivage__isnull=True)).defer("pages").order_by("date_creation", "id")
        return Response(page_data(request, rows, metadata))


def attach_reserve_status(user, rows):
    from .fast_teacher_status import teacher_reserve_status
    # The helper is invoked only on teacher endpoints, never student serializers.
    statuses = teacher_reserve_status(user, [row['id'] for row in rows])
    for row in rows:
        if row['id'] in statuses:
            row['reserve'] = statuses[row['id']]


class TeacherDocumentsView(DocumentsView):
    permission_classes = [IsTeacherUser]
    parser_classes = [MultiPartParser]
    http_method_names = ["get", "post", "head", "options"]

    def get(self, request, module_id, chapter_id):
        response = super().get(request, module_id, chapter_id)
        if response.status_code == 200:
            attach_teacher_status(response.data['results'])
            attach_reserve_status(request.user, response.data['results'])
            response['Cache-Control'] = 'private, no-store'
        return response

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
            call_parser(data, inspect=True)
        except ExtractionError as exc:
            return Response({"code": str(exc)}, status=400)
        except (ValueError, OSError, subprocess.SubprocessError):
            return Response({"code": "PDF_UNREADABLE"}, status=400)
        # Persist the original before handing off extraction; the worker sees only committed rows.
        pages, state = [], "PARTIEL"
        try:
            with transaction.atomic():
                teacher = locked_active_teacher(request.user)
                chapter = chapter_for(teacher, module_id, chapter_id, lock=True) if teacher else None
                if chapter is None:
                    return missing()
                doc = Document.objects.create(chapitre=chapter, nom=name, taille=len(data), empreinte=hashlib.sha256(data).hexdigest(), pages=pages, extraction=state)
                storage.upload(doc.pk, data)
                doc.extraction_pending = True
                return Response({**metadata(doc), "analysis": document_status(state)}, status=201)
        except storage.StorageError:
            return unavailable()


class TeacherRecentDocumentsView(ModuleBase):
    """Five newest active documents across the teacher's authorized modules."""
    permission_classes = [IsTeacherUser]
    http_method_names = ["get", "head", "options"]

    def get(self, request):
        modules = visible_modules(request.user)
        chapters = Chapitre.objects.filter(module__in=modules,date_archivage__isnull=True)
        active_docs = Document.objects.filter(chapitre__in=chapters,date_archivage__isnull=True)
        documents = with_extraction_status(Document.objects.filter(
            chapitre__module__in=modules,
            chapitre__date_archivage__isnull=True,
            date_archivage__isnull=True,
        )).select_related("chapitre__module").defer("pages").order_by("-date_creation", "-id")[:5]
        rows = [{**metadata(doc),
                 "module": doc.chapitre.module.titre,
                 "chapter": doc.chapitre.titre,
                 "created_at": doc.date_creation.isoformat()}
                for doc in documents]
        attach_teacher_status(rows)
        attach_reserve_status(request.user, rows)
        response = Response({"results": rows,"summary":{"modules":modules.count(),"chapters":chapters.count(),"documents":active_docs.count(),"published_assignments":FastAssignment.objects.filter(module__in=modules,published=True).count()}})
        response["Cache-Control"] = "private, no-store"
        return response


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


class TeacherRefillView(ModuleBase):
    permission_classes=[IsTeacherUser]
    http_method_names=['post','options']
    def post(self,request,module_id,chapter_id,document_id):
        chapter=chapter_for(request.user,module_id,chapter_id)
        if chapter is None:return missing()
        doc=Document.objects.filter(pk=document_id,chapitre=chapter,date_archivage__isnull=True,extraction__in=('PRET','PARTIEL')).first()
        if doc is None:return missing()
        from .course_knowledge import read_knowledge, VERSION
        from .v42_contract import has_ready_knowledge
        if not has_ready_knowledge(read_knowledge([doc.pk]).get(str(doc.pk)),VERSION):return Response({'code':'DOCUMENT_ANALYSIS_NOT_READY'},status=409)
        from .fast_bank import enqueue
        mode=request.data.get('mode','add') if isinstance(request.data,dict) else None
        if mode not in ('add','renew'):
            return Response({'code':'INVALID_INPUT'},status=400)
        enqueue(doc.pk,manual=True,increment=30 if mode=='renew' else 10)
        return Response({'queued':True},status=202)
