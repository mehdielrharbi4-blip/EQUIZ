from uuid import uuid4
from django.db import IntegrityError, transaction
from django.test import TestCase
from rest_framework.test import APIClient
from accounts.models import User
from accounts.jwt_service import JWTClaims
from .models import Promotion, AffectationEtudiant, AutorisationEnseignant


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
