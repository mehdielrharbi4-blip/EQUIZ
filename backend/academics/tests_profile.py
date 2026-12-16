from django.test import TestCase
from django.utils import timezone
from . import tests_modules
from .models import AutorisationEnseignant


class MyPromotionsTests(TestCase):
    user = tests_modules.ModuleTests.user
    auth = tests_modules.ModuleTests.auth
    url = "/api/academics/me/promotions/"

    def setUp(self):
        tests_modules.ModuleTests.setUp(self)

    def ids(self, user):
        self.auth(user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response["Cache-Control"])
        return {p["id"] for p in response.data["promotions"]}

    def test_only_own_student_promotion(self):
        self.assertEqual(self.ids(self.student), {str(self.p1.pk)})
        self.assertEqual(self.ids(self.other_student), {str(self.p2.pk)})
        self.assignment.fin = timezone.now()
        self.assignment.save()
        self.assertEqual(self.ids(self.student), set())

    def test_teacher_multiple_and_archive(self):
        AutorisationEnseignant.objects.create(enseignant=self.teacher, promotion=self.p2)
        self.assertEqual(self.ids(self.teacher), {str(self.p1.pk), str(self.p2.pk)})
        self.p1.date_archivage = timezone.now()
        self.p1.save()
        self.assertEqual(self.ids(self.teacher), {str(self.p2.pk)})
        self.assertEqual(self.ids(self.other_teacher), set())

    def test_admin_no_promotions_and_read_only(self):
        self.assertEqual(self.ids(self.admin), set())
        self.assertEqual(self.client.post(self.url, {}).status_code, 405)
        self.client.force_authenticate(user=None)
        self.assertEqual(self.client.get(self.url).status_code, 401)
