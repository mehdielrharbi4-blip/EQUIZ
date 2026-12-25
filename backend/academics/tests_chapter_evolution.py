from datetime import timedelta
from pathlib import Path
import json
from unittest.mock import patch

from django.test import TestCase
from django.core.cache import cache
from django.utils import timezone

from . import tests_modules
from .assignment_views import ordered
from .rag.llm_client import LLMUnavailable
from .models import AffectationEtudiant, AssignmentAttempt, Chapitre
from .models import FastAssignment, FastAssignmentSubmission


def row(number):
    return {"id": f"sample-{number}", "stem": f"Combien vaut {number} + 1 ?",
            "choices": [str(number + 1), "0", "1000", "2000"], "correct": ["A"],
            "explanations": ["On ajoute une unité.", "-", "-", "-"]}


class EvolutionTests(TestCase):
    teacher_url = tests_modules.ModuleTests.teacher_url
    user = tests_modules.ModuleTests.user
    auth = tests_modules.ModuleTests.auth
    create = tests_modules.ModuleTests.create

    def setUp(self):
        tests_modules.ModuleTests.setUp(self)
        self.classmate = self.user("STUDENT", "classmate")
        AffectationEtudiant.objects.create(etudiant=self.classmate, promotion=self.p1)
        self.module = self.create()
        self.first = Chapitre.objects.create(module=self.module, titre="Premier")
        self.second = Chapitre.objects.create(module=self.module, titre="Second")
        self.settings_url = f"{self.teacher_url}{self.module.pk}/"

    def chapter_url(self, chapter, role="teacher"):
        return f"/api/{role}/modules/{chapter.module_id}/chapters/{chapter.pk}/"

    def config(self, *chapters, count=2, **changes):
        rows = [{**row(i), "chapter": str(chapters[i % len(chapters)].pk)} for i in range(1, count + 1)]
        return {"module": str(self.module.pk), "chapters": [str(c.pk) for c in chapters],
                "difficulty": "medium", "orientations": ["knowledge"], "source": "manual",
                "questions": rows, **changes}

    def test_teacher_evaluation_uses_closed_copies_and_stable_question_identity(self):
        questions = [
            {**row(2), "source": {"chapter": str(self.first.pk), "chapter_title": self.first.titre}},
            {**row(3), "source": {"chapter": str(self.second.pk), "chapter_title": self.second.titre}},
        ]
        activity = FastAssignment.objects.create(
            module=self.module, title="TD", config={"response_format": "single"},
            questions=questions, published=True, due_at=timezone.now()-timedelta(days=1),
        )
        shuffled = {**questions[0], "choices": list(reversed(questions[0]["choices"])), "correct": ["D"]}
        FastAssignmentSubmission.objects.create(assignment=activity, student=self.student,
            questions=questions, answers=[["B"], ["A"]], score=1)
        FastAssignmentSubmission.objects.create(assignment=activity, student=self.classmate,
            questions=[questions[1], shuffled], answers=[["A"], ["B"]], score=1)
        open_assignment = FastAssignment.objects.create(
            module=self.module, title="Ouvert", config={"response_format": "single"},
            questions=questions, published=True, due_at=timezone.now()+timedelta(days=1),
        )
        FastAssignmentSubmission.objects.create(assignment=open_assignment, student=self.student,
            questions=questions, answers=[["A"], ["A"]], score=2)

        params = {"module": str(self.module.pk)}
        endpoint = "/api/teacher/statistics/"
        self.auth(self.teacher)
        stats = self.client.get(endpoint, params).data["evaluation"]
        self.assertEqual((stats["submitted"], stats["average"]), (2, 10))
        self.assertEqual([(q["correct"], q["total"]) for q in stats["questions"]], [(0, 2), (2, 2)])
        self.assertEqual({c["assignment"] for c in stats["copies"]}, {"TD"})
        stats = self.client.get(endpoint, {**params, "chapter": str(self.first.pk)}).data["evaluation"]
        self.assertEqual((stats["submitted"], stats["average"]), (2, 0))
        with patch("academics.statistics_views.chat_json", side_effect=LLMUnavailable("off")):
            self.assertEqual(self.client.post(endpoint+"summary/", params, format="json").data, {"status": "unconfigured"})
        cache.clear()  # the 15 s anti-repeat lock set by the previous call
        with patch("academics.statistics_views.chat_json", return_value={"summary": "Revoir les additions."}) as generate:
            self.assertEqual(self.client.post(endpoint+"summary/", params, format="json").data,
                {"status": "ready", "text": "Revoir les additions."})
            generate.assert_called_once()
        self.auth(self.other_teacher)
        self.assertEqual(self.client.get(endpoint, params).status_code, 404)
        self.assertEqual(self.client.post(endpoint+"summary/", params, format="json").status_code, 404)
        self.auth(self.student)
        self.assertEqual(self.client.get(endpoint, params).status_code, 403)

    def test_module_selected_mode_edit_and_collaborator_revocation(self):
        self.auth(self.teacher)
        result = self.client.patch(self.settings_url, {"enrollment_mode": "selected",
            "students": [str(self.student.pk)], "collaborators": [str(self.other_teacher.pk)]}, format="json")
        self.assertEqual(result.status_code, 200, result.data)
        self.assertEqual(result.data["nombre_etudiants"], 1)
        self.auth(self.other_teacher)
        self.assertEqual(self.client.get(f"{self.settings_url}chapters/").status_code, 200)
        self.assertEqual(self.client.patch(self.settings_url, {"collaborators": []}, format="json").status_code, 404)
        self.assertEqual(self.client.post("/api/teacher/assignments/", {
            "title": "Collaboration", "due_at": (timezone.now() + timedelta(days=1)).isoformat(),
            "config": self.config(self.first, count=1)}, format="json").status_code, 201)
        self.auth(self.classmate)
        self.assertEqual(self.client.get("/api/student/modules/").data["results"], [])
        self.assertEqual(self.client.get(f"/api/student/quiz/options/{self.module.pk}/").status_code, 404)
        self.auth(self.teacher)
        self.assertEqual(self.client.patch(self.settings_url, {"enrollment_mode": "selected",
            "students": [str(self.other_student.pk)]}, format="json").status_code, 400)
        self.assertEqual(self.client.patch(self.settings_url, {"enrollment_mode": "promotion",
            "students": [], "collaborators": []}, format="json").status_code, 200)
        self.auth(self.other_teacher)
        self.assertEqual(self.client.get(f"{self.settings_url}chapters/").status_code, 404)
        fresh = self.user("STUDENT", "new-member")
        AffectationEtudiant.objects.create(etudiant=fresh, promotion=self.p1)
        self.auth(fresh)
        self.assertEqual(self.client.get(f"/api/student/quiz/options/{self.module.pk}/").status_code, 200)

    def test_create_with_memberships_and_teacher_search(self):
        module = self.create(code="SELECTED", enrollment_mode="selected", students=[str(self.student.pk)],
                             collaborators=[str(self.other_teacher.pk)])
        self.assertEqual(module.enrollment_mode, "selected")
        self.assertEqual(list(module.selected_students.all()), [self.student])
        self.assertEqual(list(module.collaborators.all()), [self.other_teacher])
        result = self.client.get("/api/teacher/module-people/", {"module": str(module.pk), "kind": "students", "q": "classmate"})
        self.assertEqual([p["id"] for p in result.data["results"]], [str(self.classmate.pk)])

    def test_assignment_recipient_access_score_idempotency_and_snapshot(self):
        self.auth(self.teacher)
        due = timezone.now() + timedelta(days=1)
        path = "/api/teacher/assignments/"
        payload = {"title": "Calcul mental", "due_at": due.isoformat(),
                   "config": self.config(self.first, self.second, count=3)}
        for source in ("unknown", ""):
            self.assertEqual(self.client.post(path, {**payload, "config": self.config(self.first, source=source)}, format="json").status_code, 400)
        invalid = self.client.post(path, {**payload, "kind": "quiz"}, format="json")
        self.assertEqual(invalid.status_code, 400)
        self.assertIn("kind", invalid.data)
        created = self.client.post(path, {**payload, "recipients": [str(self.student.pk)]}, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        aid = created.data["id"]
        self.assertEqual(created.data["count"], 3)
        self.assertTrue(created.data["publishable"])
        stored = FastAssignment.objects.get(pk=aid)
        self.assertEqual(stored.config["count"], 3)
        self.assertTrue(all(q["source"]["chapter_title"] in ("Premier", "Second") for q in stored.questions))
        self.assertEqual(self.client.post(path + aid + "/", {"action": "publish"}, format="json").status_code, 200)
        student_path = f"/api/student/assignments/{aid}/"
        self.auth(self.classmate)
        self.assertEqual(self.client.get(student_path).status_code, 404)
        self.assertEqual(self.client.get("/api/student/assignments/").data, [])
        self.assertFalse(any(notice["id"].startswith("assignment:") for notice in self.client.get("/api/notifications/").data["results"]))
        self.auth(self.student)
        shown = self.client.get(student_path)
        self.assertEqual(shown.status_code, 200, shown.data)
        self.assertEqual(shown.data["kind"], "homework")
        self.assertFalse(AssignmentAttempt.objects.filter(assignment_id=aid).exists())
        snapshot = ordered(FastAssignment.objects.get(pk=aid), self.student)
        self.assertEqual(shown.data["questions"], self.client.get(student_path).data["questions"])
        self.assertTrue(all(set(q) == {"stem", "choices"} for q in shown.data["questions"]))
        answers = [question["correct"] for question in snapshot]
        submission = self.client.post(student_path, {"answers": answers}, format="json")
        self.assertEqual(submission.status_code, 201, submission.data)
        self.assertEqual(self.client.post(student_path, {"answers": answers}, format="json").status_code, 409)
        self.assertNotIn("questions", self.client.get(student_path).data)
        FastAssignment.objects.filter(pk=aid).update(due_at=timezone.now() - timedelta(seconds=1))
        corrected = self.client.get(student_path)
        self.assertEqual(corrected.data["score"], 3)
        self.assertEqual(FastAssignmentSubmission.objects.get(assignment_id=aid).questions, snapshot)
        stats = self.client.get("/api/student/statistics/").data["assignment_orientations"]
        self.assertEqual(stats[0]["correct"], 3)
        self.auth(self.teacher)
        self.assertEqual(self.client.post(path + aid + "/", {"action": "delete"}, format="json").status_code, 200)
        self.assertTrue(FastAssignmentSubmission.objects.filter(assignment_id=aid).exists())

    def test_old_assignment_keeps_the_order_already_frozen_for_a_student(self):
        questions = [{**row(i), "source": {"chapter": str(self.first.pk), "chapter_title": "Premier"}} for i in (1, 2)]
        old = FastAssignment.objects.create(
            module=self.module, title="Ancien", published=True, due_at=timezone.now() + timedelta(days=1),
            config={"source": "legacy", "response_format": "single", "difficulty": "medium"},
            questions=questions, question_pool=questions)
        AssignmentAttempt.objects.create(assignment=old, student=self.student, questions=questions[::-1])
        self.auth(self.student)
        shown = self.client.get(f"/api/student/assignments/{old.pk}/")
        self.assertEqual([q["stem"] for q in shown.data["questions"]], [q["stem"] for q in questions[::-1]])

    def test_example_file_questions_are_accepted_by_a_json_assignment(self):
        document = Path(__file__).resolve().parents[2] / "exemple_questions.json"
        rows = json.loads(document.read_text(encoding="utf-8"))["questions"][:30]
        self.auth(self.teacher)
        response = self.client.post("/api/teacher/assignments/", {
            "title": "Depuis JSON", "due_at": (timezone.now() + timedelta(days=1)).isoformat(),
            "config": {**self.config(self.first), "source": "json", "questions": rows},
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
