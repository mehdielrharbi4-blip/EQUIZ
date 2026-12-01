from uuid import uuid4
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from accounts.models import User
from accounts.jwt_service import JWTClaims
from .catalog import MODULE_ICONS, QUESTION_TYPES, RESPONSE_FORMATS, CHOICES_PER_QUESTION
from .models import (
    AnneeUniversitaire, Cursus, Promotion, AffectationEtudiant,
    AutorisationEnseignant, Module, Chapitre,
)


class ModuleTests(TestCase):
    teacher_url = "/api/teacher/modules/"
    student_url = "/api/student/modules/"
    admin_url = "/api/admin/modules/"

    def setUp(self):
        self.client = APIClient()
        self.admin = self.user("ADMIN", "admin")
        self.teacher = self.user("TEACHER", "teacher")
        self.other_teacher = self.user("TEACHER", "other_teacher")
        self.student = self.user("STUDENT", "student")
        self.other_student = self.user("STUDENT", "other_student")
        year = AnneeUniversitaire.objects.create(debut=2026)
        cursus = Cursus.objects.create(nom="EMINES")
        self.p1 = Promotion.objects.create(annee=year, cursus=cursus, niveau="1A", annee_diplomation=2029)
        self.p2 = Promotion.objects.create(annee=year, cursus=cursus, niveau="2A", annee_diplomation=2028)
        self.grant = AutorisationEnseignant.objects.create(enseignant=self.teacher, promotion=self.p1)
        AutorisationEnseignant.objects.create(enseignant=self.other_teacher, promotion=self.p1)
        self.assignment = AffectationEtudiant.objects.create(etudiant=self.student, promotion=self.p1)
        AffectationEtudiant.objects.create(etudiant=self.other_student, promotion=self.p2)
        self.payload = {
            "titre": "Biomédical", "code": "bio101", "icone": "🫁",
            "promotion": str(self.p1.pk), "types_autorises": ["analysis", "knowledge"],
        }

    def user(self, role, name):
        return User.objects.create_user(email=f"{name}@example.com", nom=name,
            prenom="Test", role=role, statut=User.Statut.ACTIF, auth_user_id=uuid4())

    def auth(self, user):
        self.client.force_authenticate(user=user, token=JWTClaims(
            sub=str(user.auth_user_id), session_id=str(uuid4()), role="authenticated",
            is_anonymous=False, aal="aal1", iss="https://test.supabase.co/auth/v1",
            aud="authenticated", exp=2000000000, iat=1700000000))

    def create(self, **changes):
        self.auth(self.teacher)
        response = self.client.post(self.teacher_url, {**self.payload, **changes}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        return Module.objects.get(pk=response.data["id"])

    def types_url(self, module):
        return f"{self.teacher_url}{module.pk}/types/"

    def chapter_url(self, module, teacher=False):
        base = self.teacher_url if teacher else self.student_url
        return f"{base}{module.pk}/chapters/"

    def test_catalog(self):
        self.assertEqual(MODULE_ICONS, (
            "📐", "⚛️", "⚙️", "🌡️", "🫁", "💻", "🧪", "⚡", "📊",
            "🇫🇷", "🇬🇧", "🇪🇸", "🇨🇳", "📖", "📚",
        ))
        self.assertEqual(QUESTION_TYPES, (
            "knowledge", "calculation", "analysis", "application", "code",
            "grammar", "vocabulary", "reading_comprehension",
        ))
        self.assertEqual(RESPONSE_FORMATS, ("single", "multiple"))
        self.assertEqual(CHOICES_PER_QUESTION, 4)

    def test_unauthenticated(self):
        for url in (self.teacher_url, self.student_url, self.admin_url, "/api/teacher/promotions/"):
            self.assertEqual(self.client.get(url).status_code, 401)

    def test_role_boundaries(self):
        for user, allowed in ((self.admin, self.admin_url), (self.teacher, self.teacher_url),
                              (self.student, self.student_url)):
            self.auth(user)
            for url in (self.teacher_url, self.student_url, self.admin_url):
                self.assertEqual(self.client.get(url).status_code, 200 if url == allowed else 403)
            if user != self.teacher:
                self.assertEqual(self.client.post(self.teacher_url, self.payload, format="json").status_code, 403)

    def test_teacher_promotion_scope_and_create(self):
        self.auth(self.teacher)
        result = self.client.get("/api/teacher/promotions/").data["results"]
        self.assertEqual([p["id"] for p in result], [str(self.p1.pk)])
        self.assertEqual(self.client.post(self.teacher_url, {**self.payload, "promotion": str(self.p2.pk)}, format="json").status_code, 404)
        module = self.create()
        self.assertEqual(module.code, "BIO101")
        self.assertEqual(module.enseignant, self.teacher)
        self.assertEqual(module.types_autorises, ["knowledge", "analysis"])
        self.assertEqual(self.client.get(self.teacher_url).data["results"][0]["nombre_chapitres"], 0)

    def test_invalid_input_and_extra_fields(self):
        self.auth(self.teacher)
        for changes in (
            {"titre": " "}, {"code": "BIO 101"}, {"icone": "unknown"},
            {"types_autorises": []}, {"types_autorises": ["unknown"]},
            {"types_autorises": ["knowledge", "knowledge"]},
            {"enseignant": str(self.other_teacher.pk)},
        ):
            self.assertEqual(self.client.post(self.teacher_url, {**self.payload, **changes}, format="json").status_code, 400, changes)
        self.assertFalse(Module.objects.exists())

    def test_unique_code_case_insensitive(self):
        module = self.create()
        self.assertEqual(self.client.post(self.teacher_url, {**self.payload, "code": "BIO101"}, format="json").status_code, 409)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Module.objects.create(titre="Duplicate", code=module.code.lower(), icone="📚",
                                  enseignant=self.teacher, promotion=self.p1)

    def test_teacher_ownership_and_type_updates(self):
        module = self.create()
        self.auth(self.other_teacher)
        self.assertEqual(self.client.get(self.teacher_url).data["results"], [])
        self.assertEqual(self.client.patch(self.types_url(module), {"types_autorises": ["analysis"]}, format="json").status_code, 404)
        self.assertEqual(self.client.get(self.chapter_url(module, True)).status_code, 404)
        self.auth(self.teacher)
        self.assertEqual(self.client.patch(self.types_url(module), {"types_autorises": []}, format="json").status_code, 400)
        self.assertEqual(self.client.patch(self.types_url(module), {"types_autorises": ["analysis"]}, format="json").status_code, 200)
        module.refresh_from_db()
        self.assertEqual(module.types_autorises, ["analysis"])

    def test_teacher_revocation(self):
        module = self.create()
        self.grant.fin = timezone.now()
        self.grant.save(update_fields=["fin"])
        self.assertEqual(self.client.get(self.teacher_url).data["results"], [])
        self.assertEqual(self.client.patch(self.types_url(module), {"types_autorises": ["knowledge"]}, format="json").status_code, 404)
        self.assertEqual(self.client.post(self.teacher_url, {**self.payload, "code": "NEW"}, format="json").status_code, 404)
        self.auth(self.student)
        self.assertEqual(len(self.client.get(self.student_url).data["results"]), 1)

    def test_student_promotion_and_chapters(self):
        module = self.create()
        c = Chapitre.objects.create(module=module, titre="Diffusion")
        Chapitre.objects.create(module=module, titre="Retiré", date_archivage=timezone.now())
        self.auth(self.student)
        self.assertEqual(self.client.get(self.student_url).data["results"][0]["nombre_chapitres"], 1)
        self.assertEqual(self.client.get(self.chapter_url(module)).data["results"],
                         [{"id": str(c.pk), "titre": "Diffusion"}])
        self.auth(self.other_student)
        self.assertEqual(self.client.get(self.student_url).data["results"], [])
        self.assertEqual(self.client.get(self.chapter_url(module)).status_code, 404)
        self.assignment.fin = timezone.now()
        self.assignment.save(update_fields=["fin"])
        AffectationEtudiant.objects.create(etudiant=self.student, promotion=self.p2)
        self.auth(self.student)
        self.assertEqual(self.client.get(self.student_url).data["results"], [])

    def test_admin_metadata_and_archive(self):
        module = self.create()
        c = Chapitre.objects.create(module=module, titre="Diffusion")
        self.assertEqual(self.client.delete(f"{self.admin_url}{module.pk}/").status_code, 403)
        self.auth(self.admin)
        metadata = self.client.get(self.admin_url).data["results"][0]
        self.assertEqual(set(metadata), {"id", "titre", "code", "enseignant", "promotion"})
        self.assertEqual(self.client.get(self.chapter_url(module)).status_code, 403)
        self.assertEqual(self.client.delete(f"{self.admin_url}{module.pk}/").status_code, 204)
        module.refresh_from_db()
        self.assertIsNotNone(module.date_archivage)
        self.assertTrue(Chapitre.objects.filter(pk=c.pk).exists())
        self.assertEqual(self.client.get(self.admin_url).data["results"], [])
        for user, url in ((self.teacher, self.teacher_url), (self.student, self.student_url)):
            self.auth(user)
            self.assertEqual(self.client.get(url).data["results"], [])

    def test_archived_promotion_hidden(self):
        module = self.create()
        self.p1.date_archivage = timezone.now()
        self.p1.save(update_fields=["date_archivage"])
        self.assertEqual(self.client.get(self.teacher_url).data["results"], [])
        self.auth(self.student)
        self.assertEqual(self.client.get(self.student_url).data["results"], [])
        self.assertEqual(self.client.get(self.chapter_url(module)).status_code, 404)

    def test_teacher_archives_own_chapter_and_keeps_history(self):
        module = self.create()
        c = Chapitre.objects.create(module=module, titre="Diffusion")
        url = self.chapter_url(module, True) + f"{c.pk}/"
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertEqual(self.client.delete(url).status_code, 404)
        c.refresh_from_db()
        self.assertIsNotNone(c.date_archivage)
        self.assertEqual(self.client.get(self.chapter_url(module, True)).data["results"], [])
        self.auth(self.student)
        self.assertEqual(self.client.get(self.chapter_url(module)).data["results"], [])
        self.assertEqual(self.client.get(self.student_url).data["results"][0]["nombre_chapitres"], 0)

    def test_chapter_archive_role_owner_and_promotion_boundaries(self):
        module = self.create()
        c = Chapitre.objects.create(module=module, titre="Diffusion")
        url = self.chapter_url(module, True) + f"{c.pk}/"
        for user, status in ((self.admin, 403), (self.student, 403), (self.other_teacher, 404)):
            self.auth(user)
            self.assertEqual(self.client.delete(url).status_code, status)
        self.auth(self.teacher)
        other = self.create(code="OTHER")
        self.assertEqual(self.client.delete(self.chapter_url(other, True) + f"{c.pk}/").status_code, 404)
        self.grant.fin = timezone.now()
        self.grant.save(update_fields=["fin"])
        self.assertEqual(self.client.delete(url).status_code, 404)
        c.refresh_from_db()
        self.assertIsNone(c.date_archivage)

    def test_teacher_creates_chapter_and_student_reads_it(self):
        module = self.create()
        url = self.chapter_url(module, True)
        response = self.client.post(url, {"titre": "  Introduction  "}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["titre"], "Introduction")
        self.assertEqual(Chapitre.objects.get(pk=response.data["id"]).module_id, module.pk)
        self.auth(self.student)
        self.assertEqual(self.client.get(self.chapter_url(module)).data["results"], [response.data])
        self.assertEqual(self.client.post(self.chapter_url(module), {"titre": "No"}, format="json").status_code, 405)

    def test_chapter_creation_boundaries_and_input(self):
        module = self.create()
        url = self.chapter_url(module, True)
        for user, status in ((self.admin, 403), (self.student, 403), (self.other_teacher, 404)):
            self.auth(user)
            self.assertEqual(self.client.post(url, {"titre": "No"}, format="json").status_code, status)
        self.auth(self.teacher)
        for payload in ({"titre": " "}, {"titre": "x" * 181}, {"titre": "X", "module": str(module.pk)}):
            self.assertEqual(self.client.post(url, payload, format="json").status_code, 400)
        self.grant.fin = timezone.now()
        self.grant.save(update_fields=["fin"])
        self.assertEqual(self.client.post(url, {"titre": "No"}, format="json").status_code, 404)
        self.assertFalse(Chapitre.objects.exists())

    def test_teacher_archives_own_module_only(self):
        module = self.create()
        chapter = Chapitre.objects.create(module=module, titre="Introduction")
        url = f"{self.teacher_url}{module.pk}/"
        for user, status in ((self.admin, 403), (self.student, 403), (self.other_teacher, 404)):
            self.auth(user)
            self.assertEqual(self.client.delete(url).status_code, status)
        self.auth(self.teacher)
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertEqual(self.client.delete(url).status_code, 404)
        module.refresh_from_db()
        self.assertIsNotNone(module.date_archivage)
        self.assertTrue(Chapitre.objects.filter(pk=chapter.pk).exists())
        self.auth(self.student)
        self.assertEqual(self.client.get(self.student_url).data["results"], [])
        self.assertEqual(self.client.get(self.chapter_url(module)).status_code, 404)
        self.auth(self.admin)
        self.assertEqual(self.client.get(self.admin_url).data["results"], [])

    def test_teacher_cannot_archive_after_authorization_revoked(self):
        module = self.create()
        self.grant.fin = timezone.now()
        self.grant.save(update_fields=["fin"])
        self.assertEqual(self.client.delete(f"{self.teacher_url}{module.pk}/").status_code, 404)
        module.refresh_from_db()
        self.assertIsNone(module.date_archivage)

    def test_catalog_api_and_roles(self):
        url = "/api/academics/catalog/"
        self.assertEqual(self.client.get(url).status_code, 401)
        self.auth(self.admin)
        self.assertEqual(self.client.get(url).status_code, 403)
        for user in (self.teacher, self.student):
            self.auth(user)
            result = self.client.get(url)
            self.assertEqual(result.status_code, 200)
            data = result.data
            self.assertEqual(data["version"], 2)
            self.assertEqual([o["id"] for o in data["orientations"]], list(QUESTION_TYPES))
            self.assertEqual([o["icon"] for o in data["module_icons"]], list(MODULE_ICONS))
            self.assertEqual(data["choices_per_question"], 4)
            self.assertEqual([(r["id"], r["min_correct"], r["max_correct"])
                              for r in data["response_formats"]],
                             [("single", 1, 1), ("multiple", 2, 3)])
            for entry in data["orientations"] + data["module_icons"] + data["response_formats"]:
                self.assertEqual(set(entry["labels"]), {"FR", "EN", "AR"})
                self.assertTrue(all(entry["labels"].values()))
            self.assertEqual(self.client.post(url, {}, format="json").status_code, 405)

    def test_obsolete_types_and_formats_rejected_on_modules(self):
        module = self.create()
        for obsolete in ("mcq", "multi_select", "true_false", "short_answer",
                         "matching", "definition", "diagram", "synthesis",
                         "single", "multiple", "mixed"):
            bad_types = {"types_autorises": [obsolete]}
            self.assertEqual(self.client.post(self.teacher_url,
                             {**self.payload, **bad_types, "code": "OTHER"},
                             format="json").status_code, 400)
            self.assertEqual(self.client.patch(self.types_url(module), bad_types,
                             format="json").status_code, 400)
        self.assertEqual(self.client.post(self.teacher_url,
                         {**self.payload, "format": "single"}, format="json").status_code, 400)
        module.refresh_from_db()
        self.assertEqual(module.types_autorises, ["knowledge", "analysis"])
        self.assertEqual(Module.objects.count(), 1)
