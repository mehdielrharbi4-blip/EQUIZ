"""Directory/direct creation tests; provider is mocked and never contacted."""
from unittest.mock import patch
from uuid import uuid4

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from .jwt_service import JWTClaims
from .models import User
from .account_service import CreationUncertain, creation_enabled

PATH = "/api/admin/users/"


@override_settings(EQUIZ_CREATION_ENABLED=False)
class AdminUsersTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = self.make_user("ADMIN")
        self.teacher = self.make_user("TEACHER")
        self.student = self.make_user("STUDENT")
        self.payload = {"nom": "New", "prenom": "Person", "email": "NEW@example.com", "role": "TEACHER", "password": "Example-password-123"}

    def make_user(self, role, **kwargs):
        return User.objects.create_user(email=f"{role.lower()}@example.com", nom=role, prenom="Test", role=role,
                                        statut=User.Statut.ACTIF, auth_user_id=uuid4(), **kwargs)

    def authenticate(self, user):
        claims = JWTClaims(sub=str(user.auth_user_id), session_id=str(uuid4()), role="authenticated",
                           is_anonymous=False, aal="aal1", iss="https://test.supabase.co/auth/v1",
                           aud="authenticated", exp=2000000000, iat=1700000000)
        self.client.force_authenticate(user=user, token=claims)

    def test_anonymous_denied(self):
        self.assertEqual(self.client.get(PATH).status_code, 401)
        self.assertEqual(self.client.post(PATH, self.payload, format="json").status_code, 401)

    def test_non_admin_roles_denied(self):
        for user in (self.teacher, self.student):
            self.authenticate(user)
            self.assertEqual(self.client.get(PATH).status_code, 403)
            self.assertEqual(self.client.post(PATH, self.payload, format="json").status_code, 403)

    def test_admin_directory_is_real_and_minimal(self):
        self.authenticate(self.admin)
        response = self.client.get(PATH)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["results"]), 3)
        self.assertFalse(response.data["creation_enabled"])
        self.assertIn("no-store", response["Cache-Control"])
        for entry in response.data["results"]:
            self.assertEqual(set(entry), {"id", "nom", "prenom", "email", "role", "statut", "date_creation", "identity_linked"})
            self.assertTrue(entry["identity_linked"])

    def test_directory_keeps_reversible_disabled_users(self):
        self.teacher.statut = User.Statut.DESACTIVE
        self.teacher.is_active = False
        self.teacher.date_desactivation = timezone.now()
        self.teacher.save(update_fields=["statut", "is_active", "date_desactivation"])
        self.authenticate(self.admin)
        results = self.client.get(PATH, {"statut": "DESACTIVE"}).data["results"]
        self.assertEqual([row["id"] for row in results], [str(self.teacher.pk)])
        self.assertTrue(results[0]["identity_linked"])

    def test_filters(self):
        self.authenticate(self.admin)
        response = self.client.get(PATH, {"role": "TEACHER", "statut": "ACTIF", "q": "TEACHER"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual([r["role"] for r in response.data["results"]], ["TEACHER"])
        self.assertEqual(self.client.get(PATH, {"page": 0}).status_code, 400)
        self.assertEqual(self.client.get(PATH, {"role": "OTHER"}).status_code, 400)

    def test_disabled_creation_no_write_or_network(self):
        self.authenticate(self.admin)
        with patch("accounts.admin_users.create_identity") as provider:
            response = self.client.post(PATH, self.payload, format="json")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.data["code"], "CREATION_DISABLED")
        provider.assert_not_called()
        self.assertEqual(User.objects.count(), 3)

    @override_settings(EQUIZ_CREATION_ENABLED=True, SUPABASE_AUTH_MOCK=True)
    def test_test_configuration_cannot_enable_provider(self):
        self.assertFalse(creation_enabled())

    @patch("accounts.admin_users.creation_enabled", return_value=True)
    @patch("accounts.admin_users.create_identity")
    def test_creation_success_is_active(self, provider, enabled):
        self.authenticate(self.admin)
        uid = uuid4()
        provider.return_value = uid
        response = self.client.post(PATH, self.payload, format="json")
        self.assertEqual(response.status_code, 201)
        user = User.objects.get(email="new@example.com")
        provider.assert_called_once_with(email="new@example.com", password=self.payload["password"], reservation_id=user.pk)
        self.assertEqual(user.auth_user_id, uid)
        self.assertEqual(user.statut, User.Statut.ACTIF)
        self.assertTrue(user.is_active)
        self.assertFalse(user.has_usable_password())
        self.assertTrue(response.data["identity_linked"])
        self.assertNotIn("auth_user_id", response.data)
        self.assertNotIn("password", response.data)
        self.assertNotIn(self.payload["password"], str(response.data))

    @patch("accounts.admin_users.creation_enabled", return_value=True)
    @patch("accounts.admin_users.create_identity", return_value=uuid4())
    def test_student_creation(self, provider, enabled):
        self.authenticate(self.admin)
        response = self.client.post(PATH, {**self.payload, "role": "STUDENT"}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["role"], "STUDENT")
        self.assertEqual(response.data["statut"], "ACTIF")
        provider.assert_called_once()

    @patch("accounts.admin_users.creation_enabled", return_value=True)
    @patch("accounts.admin_users.create_identity")
    def test_conflict_and_invalid_payload(self, provider, enabled):
        self.authenticate(self.admin)
        for payload in ({**self.payload, "role": "ADMIN"}, {**self.payload, "password": "short"}, {**self.payload, "password": "é" * 40}, {**self.payload, "password": 123456789012},
                        {**self.payload, "auth_user_id": str(uuid4())}):
            self.assertEqual(self.client.post(PATH, payload, format="json").status_code, 400)
        self.assertEqual(self.client.post(PATH, {**self.payload, "email": "ADMIN@example.com"}, format="json").status_code, 409)
        provider.assert_not_called()
        self.assertEqual(User.objects.count(), 3)

    @patch("accounts.admin_users.creation_enabled", return_value=True)
    @patch("accounts.admin_users.create_identity", side_effect=CreationUncertain)
    def test_uncertain_provider_retains_reservation_and_blocks_retry(self, provider, enabled):
        self.authenticate(self.admin)
        response = self.client.post(PATH, self.payload, format="json")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.data["code"], "CREATION_REVIEW_REQUIRED")
        user = User.objects.get(email="new@example.com")
        self.assertFalse(user.is_active)
        self.assertIsNone(user.auth_user_id)
        self.assertEqual(self.client.post(PATH, self.payload, format="json").status_code, 409)
        provider.assert_called_once()

    @patch("accounts.admin_users.creation_enabled", return_value=True)
    @patch("accounts.admin_users.create_identity")
    def test_provider_uuid_collision_never_overwrites_existing_account(self, provider, enabled):
        self.authenticate(self.admin)
        provider.return_value = self.teacher.auth_user_id
        response = self.client.post(PATH, self.payload, format="json")
        self.assertEqual(response.status_code, 503)
        self.assertIsNone(User.objects.get(email="new@example.com").auth_user_id)
        self.teacher.refresh_from_db()
        self.assertTrue(self.teacher.is_active)


@override_settings(SUPABASE_AUTH_MOCK=False, EQUIZ_CREATION_ENABLED=True,
                   SUPABASE_URL="https://test.supabase.co", EQUIZ_SUPABASE_SECRET_KEY="sb_secret_unit_test_only")
class CreateTransportTests(TestCase):
    @patch("accounts.account_service.build_opener")
    def test_transport_correlation(self, opener):
        import json
        from .account_service import create_identity
        uid, reservation = uuid4(), uuid4()
        response = opener.return_value.open.return_value.__enter__.return_value
        response.status = 200
        response.read.return_value = json.dumps({"id": str(uid), "email": "new@example.com", "email_confirmed_at": "2026-01-01T00:00:00Z",
            "app_metadata": {"equiz_creation_id": str(reservation)}}).encode()
        self.assertEqual(create_identity(email="new@example.com", password="Example-password-123", reservation_id=reservation), uid)
        req = opener.return_value.open.call_args.args[0]
        self.assertEqual(req.get_method(), "POST")
        self.assertEqual(req.full_url, "https://test.supabase.co/auth/v1/admin/users")
        self.assertTrue(json.loads(req.data)["email_confirm"])
        self.assertEqual(json.loads(req.data)["password"], "Example-password-123")
        self.assertEqual(json.loads(req.data)["app_metadata"]["equiz_creation_id"], str(reservation))
        self.assertEqual(req.get_header("Apikey"), "sb_secret_unit_test_only")
        # Existing identity without the new marker must not be adopted.
        response.read.return_value = json.dumps({"id": str(uid), "email": "new@example.com", "email_confirmed_at": "2026-01-01T00:00:00Z", "app_metadata": {}}).encode()
        with self.assertRaises(CreationUncertain):
            create_identity(email="new@example.com", password="Example-password-123", reservation_id=reservation)


class AccountActionTests(TestCase):
    setUp = AdminUsersTests.setUp
    make_user = AdminUsersTests.make_user
    authenticate = AdminUsersTests.authenticate

    def action(self, user, payload):
        return self.client.post(f"{PATH}{user.pk}/", payload, format="json")

    def test_action_permissions(self):
        self.assertEqual(self.action(self.teacher, {"action": "disable"}).status_code, 401)
        for actor in (self.teacher, self.student):
            self.authenticate(actor)
            self.assertEqual(self.action(self.teacher, {"action": "disable"}).status_code, 403)
        self.authenticate(self.admin)
        self.assertEqual(self.action(self.admin, {"action": "disable"}).status_code, 403)

    def test_rename_only(self):
        self.authenticate(self.admin)
        self.assertEqual(self.action(self.teacher, {"action": "rename", "nom": "New", "prenom": "Name", "role": "ADMIN"}).status_code, 400)
        self.assertEqual(self.action(self.teacher, {"action": "rename", "nom": "New", "prenom": "Name"}).status_code, 200)
        self.teacher.refresh_from_db()
        self.assertEqual((self.teacher.nom, self.teacher.prenom, self.teacher.role), ("New", "Name", "TEACHER"))

    def test_disable_and_enable_preserve_identity(self):
        self.authenticate(self.admin)
        uid = self.teacher.auth_user_id
        self.assertEqual(self.action(self.teacher, {"action": "disable"}).status_code, 200)
        self.teacher.refresh_from_db()
        self.assertFalse(self.teacher.is_active)
        self.assertIsNotNone(self.teacher.date_desactivation)
        self.assertEqual(self.action(self.teacher, {"action": "disable"}).status_code, 409)
        self.assertEqual(self.action(self.teacher, {"action": "enable"}).status_code, 200)
        self.teacher.refresh_from_db()
        self.assertTrue(self.teacher.is_active)
        self.assertIsNone(self.teacher.date_desactivation)
        self.assertEqual(self.teacher.auth_user_id, uid)

    def test_unresolved_account_cannot_be_enabled(self):
        self.authenticate(self.admin)
        user = User.objects.create_user(email="pending@example.com", nom="Pending", prenom="User", role="STUDENT")
        self.assertEqual(self.action(user, {"action": "enable"}).status_code, 409)

    @patch("accounts.admin_users.creation_enabled", return_value=True)
    @patch("accounts.admin_users.reset_identity_password")
    def test_password_reset(self, provider, enabled):
        self.authenticate(self.admin)
        self.assertEqual(self.action(self.teacher, {"action": "password", "password": "short"}).status_code, 400)
        provider.assert_not_called()
        response = self.action(self.teacher, {"action": "password", "password": "Replacement-12345"})
        self.assertEqual(response.status_code, 200)
        provider.assert_called_once_with(uid=self.teacher.auth_user_id, email=self.teacher.email, password="Replacement-12345")
        self.assertNotIn("Replacement-12345", str(response.data))
        self.teacher.refresh_from_db()
        self.assertFalse(self.teacher.has_usable_password())
        provider.side_effect = CreationUncertain
        self.assertEqual(self.action(self.teacher, {"action": "password", "password": "Replacement-12345"}).status_code, 503)


@override_settings(SUPABASE_AUTH_MOCK=False, EQUIZ_CREATION_ENABLED=True,
                   SUPABASE_URL="https://test.supabase.co", EQUIZ_SUPABASE_SECRET_KEY="sb_secret_unit_test_only")
class ResetTransportTests(TestCase):
    @patch("accounts.account_service.build_opener")
    def test_reset_transport(self, opener):
        import json
        from .account_service import reset_identity_password
        uid = uuid4()
        response = opener.return_value.open.return_value.__enter__.return_value
        response.status = 200
        response.read.return_value = json.dumps({"id": str(uid), "email": "test@example.com"}).encode()
        reset_identity_password(uid=uid, email="test@example.com", password="Replacement-12345")
        req = opener.return_value.open.call_args.args[0]
        self.assertEqual(req.get_method(), "PUT")
        self.assertEqual(req.full_url, f"https://test.supabase.co/auth/v1/admin/users/{uid}")
        self.assertEqual(json.loads(req.data), {"password": "Replacement-12345"})
        response.read.return_value = json.dumps({"id": str(uuid4()), "email": "test@example.com"}).encode()
        with self.assertRaises(CreationUncertain):
            reset_identity_password(uid=uid, email="test@example.com", password="Replacement-12345")


class DeleteAccountTests(TestCase):
    setUp = AdminUsersTests.setUp
    make_user = AdminUsersTests.make_user
    authenticate = AdminUsersTests.authenticate
    action = AccountActionTests.action

    @patch("accounts.admin_users.creation_enabled", return_value=True)
    @patch("accounts.admin_users.delete_identity")
    def test_admin_deletes_auth_but_keeps_profile(self, provider, enabled):
        self.authenticate(self.admin)
        uid = self.teacher.auth_user_id
        response = self.action(self.teacher, {"action": "delete"})
        self.assertEqual(response.status_code, 200)
        provider.assert_called_once_with(uid=uid, email=self.teacher.email)
        self.teacher.refresh_from_db()
        self.assertFalse(self.teacher.is_active)
        self.assertEqual(self.teacher.statut, User.Statut.DESACTIVE)
        self.assertIsNone(self.teacher.auth_user_id)
        self.assertEqual(self.action(self.teacher, {"action": "enable"}).status_code, 409)
        directory = self.client.get(PATH).data["results"]
        self.assertNotIn(str(self.teacher.pk), [row["id"] for row in directory])
        self.assertTrue(User.objects.filter(pk=self.teacher.pk).exists())

    @patch("accounts.admin_users.creation_enabled", return_value=True)
    @patch("accounts.admin_users.delete_identity", side_effect=CreationUncertain)
    def test_provider_failure_leaves_access_blocked(self, provider, enabled):
        self.authenticate(self.admin)
        uid = self.student.auth_user_id
        self.assertEqual(self.action(self.student, {"action": "delete"}).status_code, 503)
        self.student.refresh_from_db()
        self.assertFalse(self.student.is_active)
        self.assertEqual(self.student.auth_user_id, uid)

    @patch("accounts.admin_users.creation_enabled", return_value=True)
    @patch("accounts.admin_users.delete_identity")
    def test_protect_admin_and_deny_teacher(self, provider, enabled):
        self.authenticate(self.teacher)
        self.assertEqual(self.action(self.student, {"action": "delete"}).status_code, 403)
        self.authenticate(self.admin)
        self.assertEqual(self.action(self.admin, {"action": "delete"}).status_code, 403)
        provider.assert_not_called()

    @patch("accounts.admin_users.creation_enabled", return_value=True)
    @patch("accounts.admin_users.delete_identity")
    @patch("accounts.admin_users.create_identity", return_value=uuid4())
    def test_recreate_email_without_reusing_history(self, create, delete, enabled):
        self.authenticate(self.admin)
        self.assertEqual(self.action(self.teacher, {"action": "delete"}).status_code, 200)
        response = self.client.post(PATH, {**self.payload, "email": self.teacher.email}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertNotEqual(response.data["id"], str(self.teacher.pk))
