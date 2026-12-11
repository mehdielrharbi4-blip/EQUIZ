import hashlib
from io import BytesIO
from unittest.mock import patch
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject
from . import tests_modules
from .models import Chapitre, Document
from .document_views import extract
from .document_storage import StorageError


class DocumentTests(TestCase):
    teacher_url = tests_modules.ModuleTests.teacher_url
    user = tests_modules.ModuleTests.user
    auth = tests_modules.ModuleTests.auth
    create = tests_modules.ModuleTests.create

    def setUp(self):
        tests_modules.ModuleTests.setUp(self)
        self.module = self.create()
        self.chapter = Chapitre.objects.create(module=self.module, titre="Introduction")
        self.turl = f"/api/teacher/modules/{self.module.pk}/chapters/{self.chapter.pk}/documents/"
        self.surl = self.turl.replace("teacher", "student")
        writer = PdfWriter()
        writer.add_blank_page(width=200, height=200)
        out = BytesIO()
        writer.write(out)
        self.pdf = out.getvalue()

    def post(self):
        return self.client.post(self.turl, {"file": SimpleUploadedFile("cours.pdf", self.pdf, content_type="application/pdf")}, format="multipart")

    def test_real_parser_blank_pdf(self):
        self.assertEqual(extract(self.pdf), [""])

    def test_real_parser_text_page(self):
        writer = PdfWriter()
        page = writer.add_blank_page(width=200, height=200)
        font = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"), NameObject("/BaseFont"): NameObject("/Helvetica")})
        page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
        content = DecodedStreamObject()
        content.set_data(b"BT /F1 12 Tf 20 100 Td (E-QUIZ) Tj ET")
        page[NameObject("/Contents")] = content
        out = BytesIO()
        writer.write(out)
        self.assertEqual(extract(out.getvalue()), ["E-QUIZ"])

    @patch("academics.document_views.storage.upload")
    def test_upload_and_scope(self, upload):
        self.auth(self.teacher)
        response = self.post()
        self.assertEqual(response.status_code, 201, response.data)
        doc = Document.objects.get()
        self.assertEqual(doc.extraction, "PARTIEL")
        self.assertEqual(doc.pages, [])
        self.assertTrue(response.data["extraction_pending"])
        teacher_row=self.client.get(self.turl).data["results"][0]
        self.assertTrue(teacher_row["extraction_pending"])
        self.assertEqual(teacher_row['reserve']['validated_count'],0)
        self.assertEqual(set(teacher_row['reserve']),{'validated_count','state','ready','replenishment_pending','retry_at'})
        upload.assert_called_once_with(doc.pk, self.pdf)
        self.auth(self.student)
        self.assertEqual(self.client.get(self.surl).data["results"][0]["nom"], "cours.pdf")
        self.assertNotIn("pages", self.client.get(self.surl).data["results"][0])
        self.assertNotIn("reserve", self.client.get(self.surl).data["results"][0])
        self.auth(self.other_student)
        self.assertEqual(self.client.get(self.surl).status_code, 404)
        self.auth(self.other_teacher)
        self.assertEqual(self.post().status_code, 404)
        self.auth(self.admin)
        self.assertEqual(self.client.get(self.turl).status_code, 403)

    @patch("academics.document_views.storage.upload", side_effect=StorageError())
    def test_storage_failure_rolls_back(self, upload):
        self.auth(self.teacher)
        self.assertEqual(self.post().status_code, 503)
        self.assertFalse(Document.objects.exists())
        upload.assert_called_once()

    @patch("academics.document_views.storage.upload")
    def test_invalid_file_never_uploaded(self, upload):
        self.auth(self.teacher)
        response = self.client.post(self.turl, {"file": SimpleUploadedFile("fake.pdf", b"not a pdf")}, format="multipart")
        self.assertEqual(response.status_code, 400)
        upload.assert_not_called()

    @patch("academics.document_views.storage.download")
    def test_download_then_archive(self, download):
        doc = Document.objects.create(chapitre=self.chapter, nom="cours.pdf", taille=len(self.pdf), empreinte=hashlib.sha256(self.pdf).hexdigest(), pages=[""], extraction="SCAN")
        download.return_value = self.pdf
        self.auth(self.student)
        url = self.surl + str(doc.pk) + "/file/"
        res = self.client.get(url)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(b"".join(res.streaming_content), self.pdf)
        self.assertEqual(self.client.delete(self.turl + str(doc.pk) + "/").status_code, 403)
        self.auth(self.teacher)
        self.assertEqual(self.client.delete(self.turl + str(doc.pk) + "/").status_code, 204)
        self.auth(self.student)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.get(self.surl).data["results"], [])
        self.assertIsNotNone(Document.objects.get(pk=doc.pk).date_archivage)

    @patch("academics.document_views.storage.download")
    def test_archived_parent_prevents_access(self, download):
        doc = Document.objects.create(chapitre=self.chapter, nom="cours.pdf", taille=len(self.pdf), empreinte=hashlib.sha256(self.pdf).hexdigest(), pages=[""], extraction="SCAN")
        self.auth(self.teacher)
        chapter_url = self.turl.removesuffix("documents/")
        self.assertEqual(self.client.delete(chapter_url).status_code, 204)
        self.auth(self.student)
        self.assertEqual(self.client.get(self.surl).status_code, 404)
        self.assertEqual(self.client.get(self.surl + str(doc.pk) + "/file/").status_code, 404)
        download.assert_not_called()

    def test_recent_documents_limit_order_and_archived_exclusion(self):
        from django.utils import timezone
        from datetime import timedelta
        now = timezone.now()
        another_chapter = Chapitre.objects.create(module=self.module, titre="Suite")
        for i in range(7):
            Document.objects.create(chapitre=another_chapter if i % 2 else self.chapter,
                nom=f"cours-{i}.pdf", taille=len(self.pdf),
                empreinte=hashlib.sha256(self.pdf).hexdigest(), pages=[""],
                extraction="SCAN", date_creation=now + timedelta(seconds=i))
        Document.objects.create(chapitre=self.chapter, nom="archive.pdf", taille=len(self.pdf),
            empreinte=hashlib.sha256(self.pdf).hexdigest(), pages=[""], extraction="SCAN",
            date_creation=now + timedelta(seconds=20), date_archivage=now)
        self.auth(self.teacher)
        response = self.client.get("/api/teacher/documents/recent/")
        self.assertEqual(response.status_code, 200)
        rows = response.data["results"]
        self.assertEqual([row["nom"] for row in rows], [f"cours-{i}.pdf" for i in range(6, 1, -1)])
        self.assertEqual(rows[1]["chapter"], "Suite")
        self.assertEqual(rows[0]["module"], self.module.titre)
        self.assertEqual(rows[0]["analysis"]["state"], "BLOCKED")
        self.assertNotIn("pages", rows[0])
        self.assertIn("created_at", rows[0])
        self.auth(self.other_teacher)
        self.assertEqual(self.client.get("/api/teacher/documents/recent/").data["results"], [])
        for user in (self.student, self.admin):
            self.auth(user)
            self.assertEqual(self.client.get("/api/teacher/documents/recent/").status_code, 403)
