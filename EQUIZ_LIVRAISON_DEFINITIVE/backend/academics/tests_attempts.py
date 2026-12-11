from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from . import tests_quiz
from .models import QuizAttempt
from .attempt_service import issue_attempt, perform


class AttemptTests(TestCase):

    teacher_url = tests_quiz.QuizConfigTests.teacher_url
    user = tests_quiz.QuizConfigTests.user
    auth = tests_quiz.QuizConfigTests.auth
    create = tests_quiz.QuizConfigTests.create

    def setUp(self):
        tests_quiz.QuizConfigTests.setUp(self)

        self.data.update(
            count=10,
            difficulty="medium",
            response_format="single",
        )

        self.generated = [
            dict(
                stem=f"Question {i}",
                choices=["a", "b", "c"],
                correct=["A"],
                explanations=["Justification correcte", "-", "-"],
                difficulty="medium",
                orientation="knowledge",
                source={
                    "document": str(self.doc.pk),
                    "page": 1,
                    "excerpt": "Cours de mécanique",
                },
            )
            for i in range(10)
        ]

    def issue(self):
        return issue_attempt(
            self.student,
            "session-test",
            self.data,
            self.generated,
            option_count=3,
        )

    def action(self, result, action, answers=None):
        return perform(
            self.student,
            "session-test",
            result["id"],
            result["lease"],
            action,
            answers,
        )

    def test_submit_once_and_history(self):
        r = self.issue()

        self.assertEqual(len(r["questions"]), 10)

        for q in r["questions"]:
            self.assertEqual(len(q["choices"]), 3)
            self.assertNotIn("correct", q)
            self.assertNotIn("explanations", q)
            self.assertNotIn("source", q)

        answers = [
            ["A"], ["B"], [], ["A"], ["A"],
            ["A"], ["B"], [], ["A"], ["A"],
        ]

        status, body = self.action(r, "submit", answers)

        self.assertEqual(status, 200)
        self.assertEqual(body["score"], 12)

        self.assertEqual(
            self.action(r, "submit", [["A"]] * 10)[0],
            409,
        )

        history = self.client.get(
            "/api/student/quiz/history/"
        ).data["results"][0]

        self.assertEqual(history["correct_count"], 6)

        self.auth(self.other_student)

        self.assertEqual(
            self.client.get(
                f"/api/student/quiz/history/{r['id']}/"
            ).status_code,
            404,
        )

        self.auth(self.teacher)

        self.assertEqual(
            self.client.get(
                "/api/student/quiz/history/"
            ).status_code,
            403,
        )

    def test_lease_and_cancel(self):
        r = self.issue()

        self.assertEqual(
            perform(
                self.student,
                "wrong",
                r["id"],
                r["lease"],
                "heartbeat",
            )[0],
            404,
        )

        self.assertEqual(self.action(r, "cancel")[0], 200)

        self.assertEqual(
            self.action(r, "submit", [["A"]] * 10)[0],
            409,
        )

        self.assertEqual(
            self.client.get(
                f"/api/student/quiz/history/{r['id']}/"
            ).status_code,
            404,
        )

    def test_expiry_and_invalid_answer(self):
        r = self.issue()

        for answers in (
            [["A", "B"]] * 10,
            [["D"]] * 10,
            [["A", "A"]] * 10,
            [["A"]] * 9,
        ):
            with self.subTest(answers=answers):
                self.assertEqual(
                    self.action(r, "submit", answers)[0],
                    400,
                )

                self.assertEqual(
                    QuizAttempt.objects.get(pk=r["id"]).state,
                    "ACTIVE",
                )

        QuizAttempt.objects.filter(pk=r["id"]).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )

        self.assertEqual(self.action(r, "heartbeat")[0], 409)

        self.assertEqual(
            QuizAttempt.objects.get(pk=r["id"]).state,
            "CANCELLED",
        )

    def test_invalid_citation(self):
        self.generated[0]["source"]["page"] = 999999

        with self.assertRaises(ValidationError):
            self.issue()

        self.assertEqual(QuizAttempt.objects.count(), 0)

        self.generated[0]["source"]["page"] = 1
        self.generated[0]["source"]["excerpt"] = (
            "Extrait invente absent du document."
        )

        with self.assertRaises(ValidationError):
            self.issue()

        self.assertEqual(QuizAttempt.objects.count(), 0)

    def test_archived_source(self):
        r = self.issue()

        self.doc.date_archivage = timezone.now()
        self.doc.save()

        self.assertEqual(
            self.action(r, "submit", [["A"]] * 10)[0],
            409,
        )

    def test_wrong_owner_cannot_act(self):
        r = self.issue()

        self.assertEqual(
            perform(
                self.other_student,
                "session-test",
                r["id"],
                r["lease"],
                "cancel",
            )[0],
            404,
        )

        self.assertEqual(
            QuizAttempt.objects.get(pk=r["id"]).state,
            "ACTIVE",
        )

        self.assertEqual(
            self.client.post(
                "/api/student/quiz/attempts/",
                {"questions": self.generated},
                format="json",
            ).status_code,
            404,
        )

    def test_history_finalizes_expired_and_hides_key(self):
        r = self.issue()

        QuizAttempt.objects.filter(pk=r["id"]).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )

        result = self.client.get(
            "/api/student/quiz/history/"
        ).data["results"][0]

        self.assertEqual(result["state"], "CANCELLED")
        self.assertNotIn("questions", result)
        self.assertNotIn("lease_hash", result)
        self.assertIsNone(result["correct_count"])

    def test_legacy_configuration_rejected(self):
        for field, value in (
            ("count", 5),
            ("difficulty", "easy"),
            ("response_format", "multiple"),
        ):
            with self.subTest(field=field):
                config = {**self.data, field: value}

                with self.assertRaises(ValidationError) as exc:
                    issue_attempt(
                        self.student,
                        "session-test",
                        config,
                        self.generated,
                    )

                self.assertIn(field, exc.exception.detail)

        self.assertEqual(QuizAttempt.objects.count(), 0)

    def test_four_choices_rejected_for_new_attempt(self):
        self.generated[0]["choices"].append("d")
        self.generated[0]["explanations"].append("-")

        with self.assertRaisesRegex(
            ValidationError, "Incorrect choice or explanation count"
        ):
            self.issue()

        self.assertEqual(QuizAttempt.objects.count(), 0)

    def test_invalid_correct_key_rejected(self):
        self.generated[0]["correct"] = ["D"]

        with self.assertRaisesRegex(
            ValidationError, "Invalid choices"
        ):
            self.issue()

        self.assertEqual(QuizAttempt.objects.count(), 0)

    def test_legacy_four_choice_attempt_preserved(self):
        # Reconstitute a historical attempt only in the test DB.
        # Production issuance still requires ten questions,
        # three choices and a single correct answer.

        r = self.issue()
        attempt = QuizAttempt.objects.get(pk=r["id"])

        questions = attempt.questions[:5]

        for q in questions:
            q["choices"] = ["a", "b", "c", "d"]
            q["correct"] = ["D"]
            q["explanations"] = [
                "-", "-", "-", "Justification historique"
            ]
            q["difficulty"] = "easy"

        configuration = {
            **attempt.configuration,
            "count": 5,
            "difficulty": "easy",
        }

        QuizAttempt.objects.filter(pk=r["id"]).update(
            questions=questions,
            configuration=configuration,
        )

        status, body = self.action(
            r,
            "submit",
            [["D"]] * 5,
        )

        self.assertEqual(status, 200)
        self.assertEqual(body["score"], 20)
        self.assertEqual(len(body["questions"]), 5)

        self.assertEqual(
            body["questions"][0]["correct"],
            ["D"],
        )

        self.assertEqual(
            len(body["questions"][0]["choices"]),
            4,
        )

        response = self.client.get(
            f"/api/student/quiz/history/{r['id']}/"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["score"], 20)
