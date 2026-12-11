"""Local PostgreSQL regression tests for the teacher-only enrollment count."""
from uuid import uuid4
from django.test import TestCase
from django.utils import timezone
from accounts.models import User
from .models import (AnneeUniversitaire, Cursus, Promotion, Module, Chapitre,
                     AutorisationEnseignant, AffectationEtudiant)
from .module_views import module_rows, module_data


class EnrollmentCountTests(TestCase):
    def user(self, name, role="STUDENT", status="ACTIF"):
        return User.objects.create_user(email=f"{name}@example.com", nom=name,
            prenom="Test", role=role, statut=status, auth_user_id=uuid4(),
            date_desactivation=timezone.now() if status == "DESACTIVE" else None)

    def test_teacher_count_scope_and_distinct(self):
        teacher = self.user("teacher", "TEACHER")
        other_teacher = self.user("otherteacher", "TEACHER")
        year = AnneeUniversitaire.objects.create(debut=2026)
        cursus = Cursus.objects.create(nom="UX Test")
        promo = Promotion.objects.create(annee=year, cursus=cursus, niveau="CI1", annee_diplomation=2029)
        other = Promotion.objects.create(annee=year, cursus=cursus, niveau="CI2", annee_diplomation=2028)
        AutorisationEnseignant.objects.create(enseignant=teacher, promotion=promo)
        AutorisationEnseignant.objects.create(enseignant=other_teacher, promotion=promo)
        module = Module.objects.create(titre="Physique", code="PHY", icone="⚛️", promotion=promo, enseignant=teacher)
        Module.objects.create(titre="Autre", code="OTHER", icone="📚", promotion=promo, enseignant=other_teacher)
        Chapitre.objects.create(module=module, titre="Chapitre A")
        Chapitre.objects.create(module=module, titre="Chapitre B")
        Chapitre.objects.create(module=module, titre="Retiré", date_archivage=timezone.now())
        student = self.user("student")
        second = self.user("second")
        disabled = self.user("disabled", status="DESACTIVE")
        former = self.user("former")
        outsider = self.user("outsider")
        for user in (student, second, disabled):
            AffectationEtudiant.objects.create(etudiant=user, promotion=promo)
        now = timezone.now()
        AffectationEtudiant.objects.create(etudiant=former, promotion=promo, debut=now, fin=now)
        AffectationEtudiant.objects.create(etudiant=outsider, promotion=other)
        teacher_rows = list(module_rows(teacher))
        self.assertEqual([m.id for m in teacher_rows], [module.id])
        self.assertEqual(module_data(teacher_rows[0])["nombre_etudiants"], 2)
        self.assertEqual(module_data(teacher_rows[0])["nombre_chapitres"], 2)
        self.assertNotIn("nombre_etudiants", module_data(module_rows(student).get(pk=module.pk)))
        self.assertFalse(module_rows(other_teacher).filter(pk=module.pk).exists())

    def test_zero_is_not_missing(self):
        teacher = self.user("emptyteacher", "TEACHER")
        year = AnneeUniversitaire.objects.create(debut=2026)
        cursus = Cursus.objects.create(nom="Empty UX Test")
        promo = Promotion.objects.create(annee=year, cursus=cursus, niveau="CI1", annee_diplomation=2029)
        AutorisationEnseignant.objects.create(enseignant=teacher, promotion=promo)
        module = Module.objects.create(titre="Math", code="MAT", icone="📐", promotion=promo, enseignant=teacher)
        row = module_data(module_rows(teacher).get(pk=module.pk))
        self.assertEqual(row["nombre_etudiants"], 0)
        self.assertEqual(row["nombre_chapitres"], 0)
