# backend/academics/tests_rag_api.py
"""Tests Django pour le pipeline RAG (Ollama mocké)."""
from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from accounts.models import User
from accounts.jwt_service import JWTClaims
from .models import (
    AnneeUniversitaire, AffectationEtudiant, AutorisationEnseignant, Chapitre,
    Cursus, Document, DocumentChunk, FastAssignment, GenerationJob, Module, Promotion,
)

class RagApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.teacher = User.objects.create_user(email="teacher@example.com", nom="T", prenom="T",
            role="TEACHER", statut=User.Statut.ACTIF, auth_user_id=uuid4())
        self.student = User.objects.create_user(email="student@example.com", nom="S", prenom="S",
            role="STUDENT", statut=User.Statut.ACTIF, auth_user_id=uuid4())
        year = AnneeUniversitaire.objects.create(debut=2026)
        cursus = Cursus.objects.create(nom="EMINES")
        self.promo = Promotion.objects.create(annee=year, cursus=cursus, niveau="1A", annee_diplomation=2029)
        AutorisationEnseignant.objects.create(enseignant=self.teacher, promotion=self.promo)
        AffectationEtudiant.objects.create(etudiant=self.student, promotion=self.promo)
        self.module = Module.objects.create(titre="Info", code="INFO101", icone="💻",
            enseignant=self.teacher, promotion=self.promo, types_autorises=["knowledge", "calculation"])
        self.chapter = Chapitre.objects.create(module=self.module, titre="Chap1")

    def auth(self, user):
        self.client.force_authenticate(user=user, token=JWTClaims(
            sub=str(user.auth_user_id), session_id=str(uuid4()), role="authenticated",
            is_anonymous=False, aal="aal1", iss="https://test.supabase.co/auth/v1",
            aud="authenticated", exp=2000000000, iat=1700000000))

    def test_health_requires_teacher(self):
        self.auth(self.student)
        self.assertEqual(self.client.get("/api/teacher/rag/health/").status_code, 403)
        self.auth(self.teacher)
        with patch("academics.rag.views.jobs_module_health", return_value={"ollama": False}):
            response = self.client.get("/api/teacher/rag/health/")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["ollama"])

    def test_generate_requires_ready_document(self):
        self.auth(self.teacher)
        Document.objects.create(chapitre=self.chapter, nom="x.pdf", taille=10,
            empreinte="a" * 64, pages=[], extraction=Document.EXTRACTION_PENDING)
        response = self.client.post(
            f"/api/teacher/modules/{self.module.pk}/chapters/{self.chapter.pk}/generate/",
            {"count": 2, "difficulty": "easy", "orientation": "knowledge"}, format="json")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data["code"], "NO_INDEXED_DOCUMENT")

    @patch("academics.rag.jobs._run_job")
    def test_generate_creates_job(self, mock_run):
        self.auth(self.teacher)
        Document.objects.create(chapitre=self.chapter, nom="x.pdf", taille=10,
            empreinte="a" * 64, pages=[], extraction=Document.EXTRACTION_READY)
        response = self.client.post(
            f"/api/teacher/modules/{self.module.pk}/chapters/{self.chapter.pk}/generate/",
            {"count": 2, "difficulty": "easy", "orientation": "knowledge"}, format="json")
        self.assertEqual(response.status_code, 202)
        self.assertIn("job_id", response.data)
        self.assertEqual(response.data["status"], "QUEUED")
        self.assertEqual(GenerationJob.objects.count(), 1)

    @patch("academics.rag.jobs._run_job")
    def test_generate_busy_on_second_job(self, mock_run):
        self.auth(self.teacher)
        Document.objects.create(chapitre=self.chapter, nom="x.pdf", taille=10,
            empreinte="a" * 64, pages=[], extraction=Document.EXTRACTION_READY)
        self.client.post(
            f"/api/teacher/modules/{self.module.pk}/chapters/{self.chapter.pk}/generate/",
            {"count": 2, "difficulty": "easy", "orientation": "knowledge"}, format="json")
        response = self.client.post(
            f"/api/teacher/modules/{self.module.pk}/chapters/{self.chapter.pk}/generate/",
            {"count": 2, "difficulty": "easy", "orientation": "knowledge"}, format="json")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data["code"], "GENERATION_BUSY")

    def test_quiz_options_returns_ready_flag(self):
        self.auth(self.student)
        Document.objects.create(chapitre=self.chapter, nom="x.pdf", taille=10,
            empreinte="a" * 64, pages=[], extraction=Document.EXTRACTION_READY)
        response = self.client.get(f"/api/student/quiz/options/{self.module.pk}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["chapters"]), 1)
        self.assertTrue(response.data["chapters"][0]["ready"])

    def test_legacy_assignment_blocked_for_student(self):
        self.auth(self.teacher)
        assignment = FastAssignment.objects.create(module=self.module, title="Old",
            due_at=timezone.now() + timedelta(days=1),
            config={"source": "legacy", "response_format": "single", "difficulty": "easy", "count": 1},
            questions=[], published=True)
        self.auth(self.student)
        response = self.client.get(f"/api/student/assignments/{assignment.pk}/")
        self.assertEqual(response.status_code, 410)
        self.assertEqual(response.data["code"], "LEGACY_ASSIGNMENT")

    def _indexed_chapter(self):
        document = Document.objects.create(chapitre=self.chapter, nom="cours.pdf", taille=10,
            empreinte="b" * 64, pages=[], extraction=Document.EXTRACTION_READY)
        DocumentChunk.objects.create(document=document, idx=0, page_start=2, page_end=2,
            text="La somme de 2 et 2 vaut 4.", text_hash="h", embedding=[1.0], embed_model="m")
        return document

    def _run(self, llm):
        """Create a job without its thread, then run it synchronously."""
        from .rag import jobs
        with patch("academics.rag.jobs.threading.Thread"):
            created = jobs.create_job(owner=self.teacher, module=self.module, chapter=self.chapter,
                count=1, difficulty="easy", orientation="knowledge")
        with patch("academics.rag.jobs.chat_json_with_fallback", **llm):
            jobs._run_job(created["job_id"])
        return GenerationJob.objects.get(pk=created["job_id"])

    def test_job_draft_names_its_chapter_and_computes_support(self):
        self._indexed_chapter()
        job = self._run({"return_value": {"stem": "Combien font 2 + 2 ?", "choices": ["3", "4", "5", "6"],
            "correct": "B", "explanations": ["Non", "Oui", "Non", "Non"], "evidence": "La somme de 2 et 2 vaut 4."}})
        self.assertEqual(job.status, "DONE", job.warnings)
        draft = job.drafts[0]
        self.assertEqual((draft["source"]["chapter_title"], draft["source"]["support_score"]), ("Chap1", 1.0))
        self.assertEqual(draft["choices"]["ABCD".index(draft["correct"])], "4")
        # The draft can be turned into an AI assignment; the server resolves the chapter itself.
        self.auth(self.teacher)
        response = self.client.post("/api/teacher/assignments/", {
            "title": "IA", "due_at": (timezone.now() + timedelta(days=1)).isoformat(),
            "config": {"module": str(self.module.pk), "chapters": [str(self.chapter.pk)], "source": "ai",
                       "difficulty": "easy", "orientations": ["knowledge"],
                       "questions": [{**draft, "source": {**draft["source"], "chapter_title": "Faux"}}]},
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["chapters"], ["Chap1"])
        self.assertEqual(FastAssignment.objects.get().questions[0]["source"]["chapter_title"], "Chap1")

    def test_unreachable_model_is_reported_with_a_code(self):
        from .rag.llm_client import LLMUnavailable
        self._indexed_chapter()
        job = self._run({"side_effect": LLMUnavailable("off")})
        self.assertEqual((job.status, job.error), ("FAILED", "LLM_UNAVAILABLE"))

    def test_restart_fails_stale_jobs_and_pending_documents(self):
        from .rag.jobs import fail_stale_jobs
        document = self._indexed_chapter()
        Document.objects.filter(pk=document.pk).update(extraction=Document.EXTRACTION_PENDING)
        GenerationJob.objects.create(owner=self.teacher, module=self.module, chapter=self.chapter,
            requested_count=1, difficulty="easy", orientation="knowledge", seed=1, model="m", status="RUNNING")
        self.assertEqual(fail_stale_jobs(), 1)
        self.assertEqual(GenerationJob.objects.get().status, "FAILED")
        self.assertEqual(Document.objects.get().extraction, Document.EXTRACTION_FAILED)

    def test_synthesis_is_teacher_only_and_uses_the_local_model(self):
        self.auth(self.student)
        self.assertEqual(self.client.post("/api/ai/synthesis/", {"text": "cours"}, format="json").status_code, 403)
        self.auth(self.teacher)
        with patch("academics.gemini_service.chat_json", return_value={"synthesis": "Résumé"}):
            response = self.client.post("/api/ai/synthesis/", {"text": "cours"}, format="json")
        self.assertEqual(response.data, {"synthesis": "Résumé"})

    def test_upload_starts_indexing_after_commit(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        self.auth(self.teacher)
        url = f"/api/teacher/modules/{self.module.pk}/chapters/{self.chapter.pk}/documents/"
        with patch("academics.document_views.validate_pdf"), patch("academics.document_views.storage.upload"), \
                patch("academics.document_views.start_ingestion") as start, \
                self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(url, {"file": SimpleUploadedFile("c.pdf", b"%PDF-1.4 x")}, format="multipart")
        self.assertEqual(response.status_code, 201, response.data)
        start.assert_called_once()
        self.assertEqual(Document.objects.get().extraction, Document.EXTRACTION_PENDING)

    def test_index_lists_documents_with_their_chunk_count(self):
        self.auth(self.teacher)
        self._indexed_chapter()
        response = self.client.get(f"/api/teacher/modules/{self.module.pk}/chapters/{self.chapter.pk}/index/")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["documents"][0]["chunks"], 1)
