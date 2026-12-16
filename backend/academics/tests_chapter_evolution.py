from datetime import timedelta
from pathlib import Path
import json
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.utils import timezone

from . import tests_modules
from .models import AffectationEtudiant, AssignmentAttempt, BankImport, BankQuestion, Chapitre
from .models import FastAssignment, FastAssignmentSubmission, QuizAttempt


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

    def import_rows(self, chapter, items, **changes):
        filename = changes.pop("filename", "sample.json")
        content = changes.pop("content", json.dumps({"version": 1, "questions": items}).encode())
        count = changes.pop("expected_count", len(items))
        return self.client.post(self.chapter_url(chapter) + "bank/", {
            "file": SimpleUploadedFile(filename, content), "expected_count": count,
            "difficulty": "medium", "orientation": "knowledge", "description": "Addition d’une unité.",
            **changes,
        }, format="multipart")

    def config(self, *chapters, count=2, **changes):
        return {"module": str(self.module.pk), "chapters": [str(c.pk) for c in chapters],
                "difficulty": "medium", "count": count, "orientations": ["knowledge"], **changes}

    def test_teacher_evaluation_uses_closed_copies_and_stable_question_identity(self):
        from os import environ

        questions = [
            {**row(2), "bank_id": "q1", "source": {"chapter": str(self.first.pk), "chapter_title": self.first.titre}},
            {**row(3), "bank_id": "q2", "source": {"chapter": str(self.second.pk), "chapter_title": self.second.titre}},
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
        with patch.dict(environ, {"GEMINI_API_KEY": ""}):
            self.assertEqual(self.client.post(endpoint+"summary/", params, format="json").data, {"status": "unconfigured"})
        with patch.dict(environ, {"GEMINI_API_KEY": "test-key"}):
            with patch("academics.statistics_views.gemini_summary", return_value="Revoir les additions.") as generate:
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
        self.assertEqual(self.import_rows(self.first, [row(3)]).status_code, 201)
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

    def test_import_is_atomic_and_supports_edit_add_and_archive(self):
        self.auth(self.teacher)
        path = self.chapter_url(self.first) + "bank/"
        self.assertEqual(self.import_rows(self.first, [row(9)], filename="bank.html").status_code, 415)
        self.assertEqual(self.import_rows(self.first, [], expected_count=1, content=b"{").status_code, 400)
        self.assertEqual(self.import_rows(self.first, [row(1), row(2)], expected_count=3).status_code, 400)
        self.assertEqual(self.import_rows(self.first, [row(1), {**row(2), "correct": ["E"]}]).status_code, 400)
        self.assertEqual(self.import_rows(self.first, [row(1), row(1)]).status_code, 400)
        self.assertFalse(BankImport.objects.exists())
        self.assertEqual(self.import_rows(self.first, [row(1), row(2)]).status_code, 201)
        self.assertEqual(self.import_rows(self.first, [row(1), row(3)]).status_code, 409)
        self.assertEqual(self.client.post(path, {
            "question": row(3), "expected_count": 1, "difficulty": "medium",
            "orientation": "knowledge", "description": "Ajout individuel",
        }, format="json").status_code, 201)
        question = BankQuestion.objects.get(external_id="sample-3")
        data = row(3)
        del data["id"]
        data["stem"] = "Nouvel énoncé"
        self.assertEqual(self.client.patch(path + str(question.pk) + "/", data, format="json").status_code, 200)
        self.assertEqual(self.client.delete(path + str(question.pk) + "/").status_code, 204)
        self.assertEqual(self.client.get(path).data["total"], 2)
        self.assertEqual(BankQuestion.objects.count(), 3)
        self.auth(self.student)
        self.assertEqual(self.client.get(path).status_code, 403)

    def test_practice_only_from_selected_chapters_and_correct_after_question_removed(self):
        self.auth(self.teacher)
        self.assertEqual(self.import_rows(self.first, [row(1)]).status_code, 201)
        self.assertEqual(self.import_rows(self.second, [row(2)]).status_code, 201)
        self.auth(self.student)
        url = "/api/student/quiz/start/"
        rejected = self.client.post(url, self.config(self.first), format="json")
        self.assertEqual(rejected.status_code, 409, rejected.data)
        self.assertEqual(rejected.data["available"], 1)
        started = self.client.post(url, self.config(self.first, self.second), format="json")
        self.assertEqual(started.status_code, 201, started.data)
        ticket = started.data
        attempt = QuizAttempt.objects.get(pk=ticket["id"])
        self.assertEqual({q["source"]["chapter"] for q in attempt.questions}, {str(self.first.pk), str(self.second.pk)})
        self.assertFalse(any("correct" in q for q in ticket["questions"]))
        expected = {row(i)["stem"]: str(i + 1) for i in (1, 2)}
        for question in attempt.questions:
            self.assertEqual(question["choices"]["ABCD".index(question["correct"][0])], expected[question["stem"]])
        BankQuestion.objects.filter(chapitre=self.first).update(archived_at=timezone.now())
        submission = self.client.post(f"/api/student/quiz/attempts/{attempt.pk}/submit/", {
            "lease": ticket["lease"], "answers": [q["correct"] for q in attempt.questions],
        }, format="json")
        self.assertEqual(submission.status_code, 200, submission.data)
        self.assertEqual(submission.data["score"], 20)
        self.assertEqual(self.client.get(f"/api/student/quiz/history/{attempt.pk}/").status_code, 200)

    def test_assignment_recipient_access_score_idempotency_and_snapshot(self):
        self.auth(self.teacher)
        self.assertEqual(self.import_rows(self.first, [row(1), row(2), row(3)]).status_code, 201)
        self.assertEqual(self.import_rows(self.second, [row(4), row(5)]).status_code, 201)
        due = timezone.now() + timedelta(days=1)
        path = "/api/teacher/assignments/"
        payload = {"title": "Calcul mental", "due_at": due.isoformat(),
                   "config": self.config(self.first, self.second, count=3)}
        self.assertEqual(self.client.post(path, {**payload, "config": self.config(self.second, count=3)}, format="json").status_code, 409)
        invalid = self.client.post(path, {**payload, "kind": "quiz"}, format="json")
        self.assertEqual(invalid.status_code, 400)
        self.assertIn("kind", invalid.data)
        created = self.client.post(path, {**payload, "recipients": [str(self.student.pk)]}, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        aid = created.data["id"]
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
        snapshot = AssignmentAttempt.objects.get(assignment_id=aid, student=self.student).questions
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

    def test_model_file_conforms_to_import_format(self):
        self.auth(self.teacher)
        document = Path(__file__).resolve().parents[2] / "exemple_banque_questions.json"
        payload = json.loads(document.read_text(encoding="utf-8"))
        res = self.import_rows(self.first, payload["questions"], content=document.read_bytes())
        self.assertEqual(res.status_code, 201, res.data)
