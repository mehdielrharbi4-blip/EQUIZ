from uuid import uuid4
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import path
from .views import AdminPromotionsView
from .report_views import AdminReportsView, AdminReportDetailView
from rest_framework.test import APIClient
from accounts.models import User
from accounts.jwt_service import JWTClaims
from .models import Promotion, AffectationEtudiant, AutorisationEnseignant


urlpatterns = [
    path("api/admin/promotions/", AdminPromotionsView.as_view()),
    path("api/admin/reports/", AdminReportsView.as_view()),
    path("api/admin/reports/<uuid:report_id>/", AdminReportDetailView.as_view()),
]

@override_settings(ROOT_URLCONF=__name__)
class AcademicsTests(TestCase):
    path = "/api/admin/promotions/"

    def setUp(self):
        self.client = APIClient()
        self.admin, self.teacher, self.student = [User.objects.create_user(email=f"{r.lower()}@example.com", nom=r, prenom="Test", role=r, statut=User.Statut.ACTIF, auth_user_id=uuid4()) for r in ("ADMIN", "TEACHER", "STUDENT")]
        self.payload = {"action": "create", "annee": 2026, "cursus": "EMINES", "niveau": "1A", "annee_diplomation": 2029}

    def auth(self, user):
        self.client.force_authenticate(user=user, token=JWTClaims(sub=str(user.auth_user_id), session_id=str(uuid4()), role="authenticated", is_anonymous=False, aal="aal1", iss="https://test.supabase.co/auth/v1", aud="authenticated", exp=2000000000, iat=1700000000))

    def create(self, **kwargs):
        response = self.client.post(self.path, {**self.payload, **kwargs}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        return response.data["id"]

    def assign(self, user, promo, action="assign"):
        identity = {"email": user.email} if action == "assign" else {"user_id": str(user.pk)}
        return self.client.post(self.path, {"action": action, "promotion": promo, **identity, "role": user.role}, format="json")

    def test_denied(self):
        self.assertEqual(self.client.get(self.path).status_code, 401)
        for user in (self.teacher, self.student):
            self.auth(user)
            self.assertEqual(self.client.get(self.path).status_code, 403)
            self.assertEqual(self.client.post(self.path, self.payload, format="json").status_code, 403)

    def test_create_and_read_no_duplicates(self):
        self.auth(self.admin)
        p = self.create()
        self.assertEqual(self.client.get(self.path).data["results"][0]["id"], p)
        self.assertEqual(self.client.post(self.path, {**self.payload, "cursus": "emines", "niveau": "1a"}, format="json").status_code, 409)
        self.assertEqual(Promotion.objects.count(), 1)
        self.assertEqual(self.client.post(self.path, {**self.payload, "annee_diplomation": 2026}, format="json").status_code, 400)

    def test_transfer_keeps_history_and_unique_active(self):
        self.auth(self.admin)
        p1, p2 = self.create(), self.create(niveau="2A")
        for p in (p1, p1, p2):
            self.assertEqual(self.assign(self.student, p).status_code, 200)
        self.assertEqual(AffectationEtudiant.objects.count(), 2)
        self.assertEqual(str(AffectationEtudiant.objects.get(fin__isnull=True).promotion_id), p2)
        with self.assertRaises(IntegrityError), transaction.atomic():
            AffectationEtudiant.objects.create(etudiant=self.student, promotion_id=p1)
        self.assertEqual(self.client.get(self.path, {"promotion": p1}).data["results"], [])
        self.assertEqual(self.client.get(self.path, {"promotion": p2}).data["results"][0]["role"], "STUDENT")
        self.assertEqual(self.assign(self.student, p2, "remove").status_code, 200)
        self.assertFalse(AffectationEtudiant.objects.filter(fin__isnull=True).exists())

    def test_teacher_multiple_promotions_and_revoke(self):
        self.auth(self.admin)
        p1, p2 = self.create(), self.create(niveau="2A")
        for p in (p1, p2, p1):
            self.assertEqual(self.assign(self.teacher, p).status_code, 200)
        self.assertEqual(AutorisationEnseignant.objects.filter(fin__isnull=True).count(), 2)
        self.assertEqual(self.assign(self.teacher, p1, "remove").status_code, 200)
        self.assertEqual(AutorisationEnseignant.objects.filter(fin__isnull=True).count(), 1)
        self.assertEqual(AutorisationEnseignant.objects.count(), 2)

    def test_wrong_role_and_disabled_user(self):
        self.auth(self.admin)
        p = self.create()
        self.assertEqual(self.client.post(self.path, {"action": "assign", "promotion": p, "email": self.admin.email, "role": "STUDENT"}, format="json").status_code, 409)
        self.assertEqual(self.client.post(self.path, {"action": "assign", "promotion": p, "email": self.student.email, "role": "ADMIN"}, format="json").status_code, 400)
        from django.utils import timezone
        User.objects.filter(pk=self.student.pk).update(statut=User.Statut.DESACTIVE, is_active=False, date_desactivation=timezone.now())
        self.assertEqual(self.assign(self.student, p).status_code, 409)
        self.assertFalse(AffectationEtudiant.objects.exists())

    def test_delete_empty_promotion_admin_only(self):
        self.auth(self.admin)
        p = self.create()
        data = {"action": "delete", "promotion": p}
        for user in (self.student, self.teacher):
            self.auth(user)
            self.assertEqual(self.client.post(self.path, data, format="json").status_code, 403)
        self.auth(self.admin)
        self.assertEqual(self.client.post(self.path, data, format="json").status_code, 200)
        self.assertFalse(Promotion.objects.filter(pk=p).exists())
        self.assertEqual(self.client.post(self.path, data, format="json").status_code, 404)

    def test_delete_protects_historical_assignments_and_modules(self):
        from .models import Module
        self.auth(self.admin)
        p = self.create()
        self.assertEqual(self.assign(self.student, p).status_code, 200)
        self.assertEqual(self.assign(self.student, p, "remove").status_code, 200)
        self.assertEqual(self.client.post(self.path, {"action":"delete","promotion":p}, format="json").status_code, 200)
        self.assertIsNotNone(Promotion.objects.get(pk=p).date_archivage)
        self.assertNotIn(p,[x["id"] for x in self.client.get(self.path).data["results"]])
        self.assertTrue(AffectationEtudiant.objects.filter(promotion_id=p).exists())
        p2 = self.create(niveau="2A")
        Module.objects.create(titre="Maths", code="MATH", icone="📐", enseignant=self.teacher, promotion_id=p2)
        self.assertEqual(self.client.post(self.path, {"action":"delete","promotion":p2}, format="json").status_code, 409)
        self.assertTrue(Promotion.objects.filter(pk=p2).exists())

    def test_closed_report_history_and_immutability(self):
        from .models import SiteReport
        from django.utils import timezone
        report = SiteReport.objects.create(reporter=self.student, reason="TECHNICAL", comment="Test")
        ignored = SiteReport.objects.create(reporter=self.teacher, reason="OTHER", comment="Other", status="DISMISSED", resolved_at=timezone.now())
        path = "/api/admin/reports/"
        self.auth(self.admin)
        self.assertEqual([x['id'] for x in self.client.get(path, {'status':'ACTIVE'}).data['results']], [str(report.pk)])
        detail = path + str(report.pk) + "/"
        self.assertEqual(self.client.patch(detail, {'status':'RESOLVED','admin_comment':'Fixed'}, format='json').status_code, 200)
        report.refresh_from_db()
        closed_at = report.resolved_at
        self.assertIsNotNone(closed_at)
        self.assertEqual(self.client.get(path, {'status':'ACTIVE'}).data['results'], [])
        self.assertEqual({x['id'] for x in self.client.get(path, {'status':'HISTORY'}).data['results']}, {str(report.pk),str(ignored.pk)})
        for status in ('NEW','IN_PROGRESS','RESOLVED','DISMISSED'):
            self.assertEqual(self.client.patch(detail, {'status':status,'admin_comment':'Changed'}, format='json').status_code, 409)
        report.refresh_from_db()
        self.assertEqual((report.status,report.admin_comment,report.resolved_at), ('RESOLVED','Fixed',closed_at))
        self.auth(self.student)
        self.assertEqual(self.client.patch(detail, {'status':'NEW'}, format='json').status_code, 403)
