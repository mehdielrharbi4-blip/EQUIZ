"""Parcours d'entraînement libre de l'élève (modèle simulé)."""
from itertools import count
import json
from unittest.mock import patch

from django.test import TestCase

from .models import Chapitre, Document, DocumentChunk, GenerationJob, QuizAttempt
from .rag import jobs
from .rag.llm_client import LLMUnavailable
from . import tests_rag_api


class PracticeTests(TestCase):
    auth = tests_rag_api.RagApiTests.auth

    def setUp(self):
        tests_rag_api.RagApiTests.setUp(self)
        self.second = Chapitre.objects.create(module=self.module, titre="Chap2")
        for index, chapter in enumerate((self.chapter, self.second)):
            document = Document.objects.create(chapitre=chapter, nom=f"c{index}.pdf", taille=10,
                empreinte=str(index) * 64, pages=[], extraction=Document.EXTRACTION_READY)
            DocumentChunk.objects.create(document=document, idx=0, page_start=index + 1, page_end=index + 1,
                text=f"Cours numéro {index} sur la somme.", text_hash=str(index), embedding=[1.0], embed_model="m")

    def body(self, **changes):
        return {"module": str(self.module.pk), "chapters": [str(self.chapter.pk), str(self.second.pk)],
                "difficulty": "easy", "count": 4, **changes}

    def generate(self, llm=None, **changes):
        numbers = count(1)

        def answer(messages, schema, **kwargs):
            n = next(numbers)
            return {"stem": f"Question {n} ?", "choices": ["un", "deux", "trois", "quatre"], "correct": "B",
                    "explanations": ["a", "b", "c", "d"], "evidence": "somme"}

        with patch("academics.rag.jobs.threading.Thread") as thread:
            response = self.client.post("/api/student/quiz/generate/", self.body(**changes), format="json")
        if response.status_code == 202:
            job_id, documents, practice = thread.call_args.kwargs["args"]
            with patch("academics.rag.jobs.chat_json_with_fallback", side_effect=llm or answer):
                jobs._run_job(job_id, documents, practice)
        return response

    def test_student_generates_takes_and_is_graded(self):
        self.auth(self.student)
        response = self.generate()
        self.assertEqual(response.status_code, 202, response.data)
        base = f"/api/student/quiz/jobs/{response.data['job_id']}/"
        status = self.client.get(base)
        self.assertEqual(status.data["status"], "DONE")
        self.assertNotIn("Question", json.dumps(status.data))
        self.assertNotIn("correct", json.dumps(status.data))
        self.assertEqual(self.client.get("/api/student/quiz/generate/").data["job"]["id"], response.data["job_id"])

        ticket = self.client.post(base + "attempt/", {}, format="json")
        self.assertEqual(ticket.status_code, 201, ticket.data)
        self.assertEqual(len(ticket.data["questions"]), 4)
        self.assertEqual(set(ticket.data["questions"][0]), {"stem", "choices", "difficulty"})
        self.assertEqual(self.client.post(base + "attempt/", {}, format="json").status_code, 409)

        attempt = QuizAttempt.objects.get(pk=ticket.data["id"])
        self.assertEqual({q["source"]["chapter_title"] for q in attempt.questions}, {"Chap1", "Chap2"})
        self.assertEqual({q["orientation"] for q in attempt.questions}, {"knowledge", "calculation"})
        result = self.client.post(f"/api/student/quiz/attempts/{attempt.pk}/submit/",
            {"lease": ticket.data["lease"], "answers": [q["correct"] for q in attempt.questions]}, format="json")
        self.assertEqual(result.status_code, 200, result.data)
        self.assertEqual(result.data["score"], 20)
        self.assertEqual(self.client.get("/api/student/quiz/history/").data["results"][0]["count"], 4)

    def test_job_of_another_student_and_unassigned_module_are_hidden(self):
        self.auth(self.student)
        job_id = self.generate(count=1).data["job_id"]
        other = type(self.student).objects.create_user(email="other@example.com", nom="O", prenom="O",
            role="STUDENT", statut="ACTIF", auth_user_id="5f0c9f4a-6a8e-4b55-9a57-3f0a7a9e1c11")
        self.auth(other)
        for response in (self.client.get(f"/api/student/quiz/jobs/{job_id}/"),
                         self.client.post(f"/api/student/quiz/jobs/{job_id}/attempt/", {}, format="json"),
                         self.client.post("/api/student/quiz/generate/", self.body(), format="json")):
            self.assertEqual(response.status_code, 404)

    def test_teacher_cannot_use_the_practice_route(self):
        self.auth(self.teacher)
        self.assertEqual(self.client.post("/api/student/quiz/generate/", self.body(), format="json").status_code, 403)

    def test_chapter_without_analysed_course_and_count_limit(self):
        self.auth(self.student)
        empty = Chapitre.objects.create(module=self.module, titre="Vide")
        self.assertEqual(self.generate(chapters=[str(empty.pk)]).data["code"], "NO_INDEXED_DOCUMENT")
        self.assertEqual(self.generate(count=21).status_code, 400)
        self.assertEqual(self.generate(orientations=["code"]).status_code, 400)

    def test_one_active_generation_per_student(self):
        self.auth(self.student)
        with patch("academics.rag.jobs.threading.Thread"):
            first = self.client.post("/api/student/quiz/generate/", self.body(), format="json")
            second = self.client.post("/api/student/quiz/generate/", self.body(), format="json")
        self.assertEqual((first.status_code, second.status_code), (202, 409))
        self.assertEqual(second.data["code"], "GENERATION_BUSY")
        cancelled = self.client.post(f"/api/student/quiz/jobs/{first.data['job_id']}/cancel/", {}, format="json")
        self.assertEqual(cancelled.status_code, 200)
        self.assertEqual(GenerationJob.objects.get().status, "CANCELLED")

    def test_unreachable_model_fails_fast(self):
        self.auth(self.student)
        calls = []

        def down(*args, **kwargs):
            calls.append(1)
            raise LLMUnavailable("off")

        response = self.generate(llm=down)
        job = self.client.get(f"/api/student/quiz/jobs/{response.data['job_id']}/").data
        self.assertEqual((job["status"], job["error"]), ("FAILED", "LLM_UNAVAILABLE"))
        self.assertEqual(len(calls), 3)
