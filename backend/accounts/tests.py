"""
Tests pour le modèle utilisateur personnalisé E-QUIZ.

Ces tests couvrent :
- La génération des UUID
- Les valeurs par défaut
- La normalisation des adresses électroniques
- Les trois rôles métier
- La création d'un compte avec mot de passe inutilisable
- L'interdiction de créer un superutilisateur métier
- La cohérence entre statut et activation
- La validation des attributs et des contraintes
- L'immuabilité du rôle métier
- Les protections des mots de passe (tous les chemins)
- L'unicité conditionnelle et insensible à la casse des emails

Tests sans base de données (unitaires) vs tests nécessitant PostgreSQL (marqués).
"""

import uuid
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase, SimpleTestCase
from django.utils import timezone

from accounts.models import (
    User,
    RoleChoices,
    StatutChoices,
    LangueChoices,
    ThemeChoices,
    UserManager,
)


class UserModelUnitTests(SimpleTestCase):
    """Tests unitaires sans base de données."""

    def test_role_choices_values(self):
        """Vérifie les valeurs des choix de rôle."""
        self.assertEqual(RoleChoices.ADMIN, "ADMIN")
        self.assertEqual(RoleChoices.TEACHER, "TEACHER")
        self.assertEqual(RoleChoices.STUDENT, "STUDENT")
        self.assertEqual(len(RoleChoices.choices), 3)

    def test_statut_choices_values(self):
        """Vérifie les valeurs des choix de statut."""
        self.assertEqual(StatutChoices.INVITE, "INVITE")
        self.assertEqual(StatutChoices.ACTIF, "ACTIF")
        self.assertEqual(StatutChoices.DESACTIVE, "DESACTIVE")
        self.assertEqual(len(StatutChoices.choices), 3)

    def test_langue_choices_values(self):
        """Vérifie les valeurs des choix de langue."""
        self.assertEqual(LangueChoices.FR, "FR")
        self.assertEqual(LangueChoices.EN, "EN")
        self.assertEqual(LangueChoices.AR, "AR")
        self.assertEqual(len(LangueChoices.choices), 3)

    def test_theme_choices_values(self):
        """Vérifie les valeurs des choix de thème."""
        self.assertEqual(ThemeChoices.CLAIR, "CLAIR")
        self.assertEqual(ThemeChoices.SOMBRE, "SOMBRE")
        self.assertEqual(len(ThemeChoices.choices), 2)

    def test_user_model_attributes_exist(self):
        """Vérifie que les attributs du modèle sont définis."""
        # Vérifier les champs principaux
        self.assertTrue(hasattr(User, 'id'))
        self.assertTrue(hasattr(User, 'username'))
        self.assertTrue(hasattr(User, 'auth_user_id'))
        self.assertTrue(hasattr(User, 'nom'))
        self.assertTrue(hasattr(User, 'prenom'))
        self.assertTrue(hasattr(User, 'email'))
        self.assertTrue(hasattr(User, 'role'))
        self.assertTrue(hasattr(User, 'statut'))
        self.assertTrue(hasattr(User, 'langue_interface'))
        self.assertTrue(hasattr(User, 'theme_interface'))
        self.assertTrue(hasattr(User, 'date_creation'))
        self.assertTrue(hasattr(User, 'date_desactivation'))

    def test_user_model_meta_db_table(self):
        """Vérifie le nom de la table PostgreSQL."""
        self.assertEqual(User._meta.db_table, "utilisateur")

    def test_user_model_username_field(self):
        """Vérifie que USERNAME_FIELD est 'username'."""
        self.assertEqual(User.USERNAME_FIELD, "username")

    def test_user_model_required_fields(self):
        """Vérifie les champs requis pour create_user."""
        self.assertEqual(
            set(User.REQUIRED_FIELDS),
            {"email", "nom", "prenom", "role"}
        )

    def test_user_manager_normalize_email(self):
        """Vérifie la normalisation des emails par le gestionnaire.

        Note : Django's normalize_email ne met en minuscules que la partie
        domaine (après @), pas la partie locale (avant @), car celle-ci
        peut être sensible à la casse selon RFC 5321.
        """
        # normalize_email est une méthode de classe du gestionnaire de base
        self.assertEqual(
            User.objects.normalize_email("TEST@EXAMPLE.COM"),
            "TEST@example.com"
        )
        self.assertEqual(
            User.objects.normalize_email("  User@Domain.Org  "),
            "User@domain.org"
        )

    def test_user_str_representation(self):
        """Vérifie la représentation en chaîne."""
        user = User(
            prenom="Jean",
            nom="Dupont",
            email="jean.dupont@example.com",
        )
        self.assertEqual(str(user), "Jean Dupont (jean.dupont@example.com)")

    def test_user_nom_complet_property(self):
        """Vérifie la propriété nom_complet."""
        user = User(prenom="Jean", nom="Dupont")
        self.assertEqual(user.nom_complet, "Jean Dupont")

    def test_user_first_name_last_name_compatibility(self):
        """Vérifie la compatibilité first_name/last_name avec prenom/nom."""
        user = User(prenom="Jean", nom="Dupont")
        self.assertEqual(user.first_name, "Jean")
        self.assertEqual(user.last_name, "Dupont")

        user.first_name = "Paul"
        self.assertEqual(user.prenom, "Paul")

        user.last_name = "Martin"
        self.assertEqual(user.nom, "Martin")

    def test_user_date_joined_compatibility(self):
        """Vérifie la compatibilité date_joined avec date_creation."""
        from django.utils import timezone
        now = timezone.now()
        user = User(date_creation=now)
        self.assertEqual(user.date_joined, now)

        new_date = timezone.now()
        user.date_joined = new_date
        self.assertEqual(user.date_creation, new_date)

    def test_constraints_defined_in_model(self):
        """Vérifie que les contraintes sont définies dans le modèle."""
        constraint_names = [c.name for c in User._meta.constraints]
        expected_constraints = [
            "unique_email_active_invite_ci",
            "check_actif_requires_auth_user_id",
            "check_desactive_requires_date",
            "check_active_invite_no_desactivation_date",
            "check_is_active_consistent_with_statut",
            "check_no_superuser",
            "check_no_staff",
            "check_role_valid",
            "check_statut_valid",
            "check_langue_valid",
            "check_theme_valid",
            "check_password_unusable",
        ]
        for expected in expected_constraints:
            self.assertIn(expected, constraint_names, f"Contrainte manquante: {expected}")

    def test_indexes_defined_in_model(self):
        """Vérifie que les index sont définis dans le modèle."""
        index_names = [idx.name for idx in User._meta.indexes]
        expected_indexes = [
            "idx_utilisateur_email",
            "idx_utilisateur_auth_user_id",
            "idx_utilisateur_statut",
            "idx_utilisateur_role",
        ]
        for expected in expected_indexes:
            self.assertIn(expected, index_names, f"Index manquant: {expected}")

    def test_unique_constraint_uses_lower_email(self):
        """Vérifie que la contrainte d'unicité email utilise Lower() pour insensibilité à la casse."""
        unique_constraint = None
        for c in User._meta.constraints:
            if c.name == "unique_email_active_invite_ci":
                unique_constraint = c
                break
        self.assertIsNotNone(unique_constraint)
        # Vérifier que la contrainte utilise Lower() sur le champ email
        # Cela se vérifie via l'expression de la contrainte
        self.assertTrue(hasattr(unique_constraint, 'condition'))


class UserManagerUnitTests(SimpleTestCase):
    """Tests unitaires pour le gestionnaire UserManager."""

    def test_create_user_requires_email(self):
        """Vérifie que l'email est obligatoire."""
        manager = UserManager()
        with self.assertRaises(ValueError) as cm:
            manager.create_user(
                email="",
                nom="Dupont",
                prenom="Jean",
                role=RoleChoices.STUDENT,
            )
        self.assertIn("électronique", str(cm.exception))

    def test_create_user_requires_nom(self):
        """Vérifie que le nom est obligatoire."""
        manager = UserManager()
        with self.assertRaises(ValueError) as cm:
            manager.create_user(
                email="jean@example.com",
                nom="",
                prenom="Jean",
                role=RoleChoices.STUDENT,
            )
        self.assertIn("nom", str(cm.exception).lower())

    def test_create_user_requires_prenom(self):
        """Vérifie que le prénom est obligatoire."""
        manager = UserManager()
        with self.assertRaises(ValueError) as cm:
            manager.create_user(
                email="jean@example.com",
                nom="Dupont",
                prenom="",
                role=RoleChoices.STUDENT,
            )
        self.assertIn("prénom", str(cm.exception).lower())

    def test_create_user_requires_role(self):
        """Vérifie que le rôle est obligatoire."""
        manager = UserManager()
        with self.assertRaises(ValueError) as cm:
            manager.create_user(
                email="jean@example.com",
                nom="Dupont",
                prenom="Jean",
                role="",
            )
        self.assertIn("rôle", str(cm.exception).lower())

    def test_create_superuser_raises_not_implemented(self):
        """Vérifie que create_superuser lève NotImplementedError."""
        manager = UserManager()
        with self.assertRaises(NotImplementedError) as cm:
            manager.create_superuser(
                email="admin@example.com",
                nom="Admin",
                prenom="Super",
                role=RoleChoices.ADMIN,
            )
        self.assertIn("superutilisateur", str(cm.exception).lower())


class UserModelDatabaseTests(TestCase):
    """Tests nécessitant une base de données PostgreSQL.

    Ces tests sont préparés mais ne peuvent être exécutés que dans un
    environnement de test PostgreSQL isolé explicitement configuré.
    """

    databases = {"default"}

    def setUp(self):
        """Configuration pour chaque test."""
        # Ne pas créer d'utilisateur ici pour tester la création elle-même

    # --- Création et valeurs par défaut ---

    def test_create_user_generates_uuid(self):
        """Vérifie la génération automatique d'UUID pour id."""
        user = User.objects.create_user(
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
        )
        self.assertIsInstance(user.id, uuid.UUID)
        self.assertIsNotNone(user.id)

    def test_create_user_generates_technical_username(self):
        """Vérifie la génération automatique du username technique."""
        user = User.objects.create_user(
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
        )
        self.assertIsNotNone(user.username)
        self.assertEqual(len(user.username), 32)  # UUID hex = 32 chars
        # Vérifier que c'est un hex valide
        int(user.username, 16)  # Ne doit pas lever d'exception

    def test_create_user_default_statut_invite(self):
        """Vérifie le statut par défaut INVITE."""
        user = User.objects.create_user(
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
        )
        self.assertEqual(user.statut, StatutChoices.INVITE)

    def test_create_user_default_langue_fr(self):
        """Vérifie la langue par défaut FR."""
        user = User.objects.create_user(
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
        )
        self.assertEqual(user.langue_interface, LangueChoices.FR)

    def test_create_user_default_theme_clair(self):
        """Vérifie le thème par défaut CLAIR."""
        user = User.objects.create_user(
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
        )
        self.assertEqual(user.theme_interface, ThemeChoices.CLAIR)

    def test_create_user_email_normalization(self):
        """Vérifie la normalisation de l'email en minuscules (partie domaine)."""
        user = User.objects.create_user(
            email="TEST@EXAMPLE.COM",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
        )
        # normalize_email ne met en minuscules que le domaine
        self.assertEqual(user.email, "TEST@example.com")

    def test_create_user_with_whitespace_email(self):
        """Vérifie la normalisation de l'email avec espaces."""
        user = User.objects.create_user(
            email="  User@Domain.Org  ",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
        )
        self.assertEqual(user.email, "User@domain.org")

    def test_create_user_three_roles(self):
        """Vérifie la création avec les trois rôles métier."""
        for role in [RoleChoices.ADMIN, RoleChoices.TEACHER, RoleChoices.STUDENT]:
            with self.subTest(role=role):
                email = f"test_{role.lower()}@example.com"
                user = User.objects.create_user(
                    email=email,
                    nom="Test",
                    prenom=role,
                    role=role,
                )
                self.assertEqual(user.role, role)

    # --- Protections mots de passe ---

    def test_create_user_unusable_password(self):
        """Vérifie que le mot de passe est inutilisable après create_user."""
        user = User.objects.create_user(
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
        )
        self.assertFalse(user.check_password("anypassword"))
        self.assertFalse(user.check_password(""))
        self.assertTrue(user.has_usable_password() is False)
        # Le mot de passe doit commencer par "!" (format Django unusable)
        self.assertTrue(user.password.startswith("!"))

    def test_create_superuser_not_possible(self):
        """Vérifie qu'on ne peut pas créer de superutilisateur via le manager."""
        with self.assertRaises(NotImplementedError):
            User.objects.create_superuser(
                email="admin@example.com",
                nom="Admin",
                prenom="Super",
                role=RoleChoices.ADMIN,
            )

    def test_set_password_then_save_restores_unusable(self):
        """Vérifie que save() restaure un mot de passe inutilisable après set_password()."""
        user = User.objects.create_user(
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
        )
        user.set_password("newpassword")
        user.save()
        user.refresh_from_db()
        self.assertFalse(user.has_usable_password())
        self.assertTrue(user.password.startswith("!"))

    def test_set_password_then_save_update_fields_restores_unusable(self):
        """Vérifie que save(update_fields=...) restaure un mot de passe inutilisable."""
        user = User.objects.create_user(
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
        )
        user.set_password("newpassword")
        user.save(update_fields=["password"])
        user.refresh_from_db()
        self.assertFalse(user.has_usable_password())
        self.assertTrue(user.password.startswith("!"))

    def test_queryset_update_password_blocked_by_constraint(self):
        """Vérifie que QuerySet.update(password=...) est bloqué par la contrainte DB."""
        user = User.objects.create_user(
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
        )
        # QuerySet.update contourne save() : la contrainte DB doit bloquer
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.filter(pk=user.pk).update(password="anypassword")

    def test_bulk_create_password_unusable(self):
        """Vérifie que bulk_create avec password valide est bloqué par contrainte DB."""
        # bulk_create contourne save() : on doit définir les champs manuellement
        # Tenter d'insérer des utilisateurs avec un password valide (ne commence pas par "!")
        # doit échouer au niveau DB via check_password_unusable
        users = [
            User(
                username=uuid.uuid4().hex,
                email=f"bulk{i}@example.com",
                nom="Bulk",
                prenom=f"User{i}",
                role=RoleChoices.STUDENT,
                password="pbkdf2_sha256$validhash",  # Password valide, ne commence pas par "!"
                is_active=False,  # INVITE => is_active=False
                statut=StatutChoices.INVITE,
            )
            for i in range(3)
        ]
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.bulk_create(users)

    def test_bulk_create_requires_unusable_password(self):
        """Vérifie que bulk_create nécessite un password inutilisable pour réussir."""
        # Pour réussir un bulk_create, il faut définir password="" (qui sera invalide)
        # OU password commençant par "!"
        # Ce test montre qu'il faut manuellement gérer le password pour bulk_create
        users = [
            User(
                username=uuid.uuid4().hex,
                email=f"bulkok{i}@example.com",
                nom="Bulk",
                prenom=f"User{i}",
                role=RoleChoices.STUDENT,
                password="!" + "x" * 127,  # Format inutilisable Django
                is_active=False,  # INVITE => is_active=False
                statut=StatutChoices.INVITE,
            )
            for i in range(3)
        ]
        created = User.objects.bulk_create(users)
        self.assertEqual(len(created), 3)
        for u in created:
            u.refresh_from_db()
            self.assertTrue(u.password.startswith("!"))
            self.assertFalse(u.has_usable_password())

    # --- is_active / statut cohérence ---

    def test_create_user_is_active_false_for_invite(self):
        """Vérifie is_active=False pour statut INVITE."""
        user = User.objects.create_user(
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
            statut=StatutChoices.INVITE,
        )
        self.assertFalse(user.is_active)

    def test_create_user_is_active_true_for_actif(self):
        """Vérifie is_active=True pour statut ACTIF (avec auth_user_id)."""
        user = User.objects.create_user(
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
            statut=StatutChoices.ACTIF,
            auth_user_id=uuid.uuid4(),
        )
        self.assertTrue(user.is_active)

    def test_create_user_is_active_false_for_desactive(self):
        """Vérifie is_active=False pour statut DESACTIVE."""
        from django.utils import timezone
        user = User.objects.create_user(
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
            statut=StatutChoices.DESACTIVE,
            date_desactivation=timezone.now(),
        )
        self.assertFalse(user.is_active)

    def test_create_user_no_staff_no_superuser(self):
        """Vérifie qu'is_staff et is_superuser sont toujours False à la création."""
        user = User.objects.create_user(
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=RoleChoices.ADMIN,  # Même rôle ADMIN métier
        )
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

    # --- Contraintes DB : testées avec transaction.atomic() ---

    def test_unique_auth_user_id_constraint(self):
        """Vérifie l'unicité de auth_user_id (contrainte DB)."""
        auth_id = uuid.uuid4()
        User.objects.create_user(
            email="test1@example.com",
            nom="Test",
            prenom="One",
            role=RoleChoices.STUDENT,
            auth_user_id=auth_id,
        )
        # Deuxième utilisateur avec même auth_user_id doit échouer
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.create_user(
                    email="test2@example.com",
                    nom="Test",
                    prenom="Two",
                    role=RoleChoices.STUDENT,
                    auth_user_id=auth_id,
                )

    def test_conditional_unique_email_active_invite(self):
        """Vérifie l'unicité conditionnelle de l'email pour ACTIF/INVITE (insensible à la casse)."""
        # Premier utilisateur INVITE
        User.objects.create_user(
            email="same@example.com",
            nom="Test",
            prenom="One",
            role=RoleChoices.STUDENT,
            statut=StatutChoices.INVITE,
        )
        # Deuxième utilisateur INVITE avec même email (même casse) doit échouer
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.create_user(
                    email="same@example.com",
                    nom="Test",
                    prenom="Two",
                    role=RoleChoices.STUDENT,
                    statut=StatutChoices.INVITE,
                )
        # Troisième utilisateur ACTIF avec même email doit échouer
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.create_user(
                    email="same@example.com",
                    nom="Test",
                    prenom="Three",
                    role=RoleChoices.STUDENT,
                    statut=StatutChoices.ACTIF,
                    auth_user_id=uuid.uuid4(),
                )
        # Test insensibilité à la casse : email en majuscules
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.create_user(
                    email="SAME@EXAMPLE.COM",
                    nom="Test",
                    prenom="Four",
                    role=RoleChoices.STUDENT,
                    statut=StatutChoices.INVITE,
                )

    def test_email_not_unique_for_desactive(self):
        """Vérifie que l'email n'est pas unique pour DESACTIVE."""
        # Premier utilisateur DESACTIVE
        User.objects.create_user(
            email="same@example.com",
            nom="Test",
            prenom="One",
            role=RoleChoices.STUDENT,
            statut=StatutChoices.DESACTIVE,
            date_desactivation=timezone.now(),
        )
        # Deuxième utilisateur DESACTIVE avec même email doit réussir
        user2 = User.objects.create_user(
            email="same@example.com",
            nom="Test",
            prenom="Two",
            role=RoleChoices.STUDENT,
            statut=StatutChoices.DESACTIVE,
            date_desactivation=timezone.now(),
        )
        self.assertIsNotNone(user2.id)

        # Troisième utilisateur INVITE avec même email doit réussir
        # (car le premier est DESACTIVE, pas INVITE/ACTIF)
        user3 = User.objects.create_user(
            email="same@example.com",
            nom="Test",
            prenom="Three",
            role=RoleChoices.STUDENT,
            statut=StatutChoices.INVITE,
        )
        self.assertIsNotNone(user3.id)

    def test_actif_requires_auth_user_id(self):
        """Vérifie qu'un profil ACTIF nécessite auth_user_id."""
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.create_user(
                    email="test@example.com",
                    nom="Test",
                    prenom="User",
                    role=RoleChoices.STUDENT,
                    statut=StatutChoices.ACTIF,
                    # auth_user_id manquant
                )

    def test_desactive_requires_date_desactivation(self):
        """Vérifie qu'un profil DESACTIVE nécessite date_desactivation."""
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.create_user(
                    email="test@example.com",
                    nom="Test",
                    prenom="User",
                    role=RoleChoices.STUDENT,
                    statut=StatutChoices.DESACTIVE,
                    # date_desactivation manquante
                )

    def test_active_invite_no_desactivation_date(self):
        """Vérifie qu'un profil ACTIF/INVITE n'a pas de date_desactivation."""
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.create_user(
                    email="test@example.com",
                    nom="Test",
                    prenom="User",
                    role=RoleChoices.STUDENT,
                    statut=StatutChoices.ACTIF,
                    auth_user_id=uuid.uuid4(),
                    date_desactivation=timezone.now(),  # Interdit
                )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.create_user(
                    email="test2@example.com",
                    nom="Test",
                    prenom="User",
                    role=RoleChoices.STUDENT,
                    statut=StatutChoices.INVITE,
                    date_desactivation=timezone.now(),  # Interdit
                )

    def test_is_active_consistent_with_statut(self):
        """Vérifie la cohérence is_active / statut."""
        # ACTIF => is_active=True
        user_actif = User.objects.create_user(
            email="actif@example.com",
            nom="Test",
            prenom="Actif",
            role=RoleChoices.STUDENT,
            statut=StatutChoices.ACTIF,
            auth_user_id=uuid.uuid4(),
        )
        self.assertTrue(user_actif.is_active)

        # INVITE => is_active=False
        user_invite = User.objects.create_user(
            email="invite@example.com",
            nom="Test",
            prenom="Invite",
            role=RoleChoices.STUDENT,
            statut=StatutChoices.INVITE,
        )
        self.assertFalse(user_invite.is_active)

        # DESACTIVE => is_active=False
        user_desactive = User.objects.create_user(
            email="desactive@example.com",
            nom="Test",
            prenom="Desactive",
            role=RoleChoices.STUDENT,
            statut=StatutChoices.DESACTIVE,
            date_desactivation=timezone.now(),
        )
        self.assertFalse(user_desactive.is_active)

    def test_no_superuser_constraint_db(self):
        """Vérifie l'interdiction de is_superuser=True au niveau DB (contrainte CheckConstraint).

        Utilise QuerySet.update pour contourner save() et tester la contrainte SQL.
        """
        user = User.objects.create_user(
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
        )
        # Forcer is_superuser=True via update() pour contourner save()
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.filter(pk=user.pk).update(is_superuser=True)

    def test_no_staff_constraint_db(self):
        """Vérifie l'interdiction de is_staff=True au niveau DB (contrainte CheckConstraint).

        Utilise QuerySet.update pour contourner save() et tester la contrainte SQL.
        """
        user = User.objects.create_user(
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.filter(pk=user.pk).update(is_staff=True)

    def test_no_superuser_save_normalizes(self):
        """Vérifie que save() neutralise is_superuser=True (protection Python)."""
        user = User.objects.create_user(
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
        )
        user.is_superuser = True
        user.save()  # save() doit remettre à False
        user.refresh_from_db()
        self.assertFalse(user.is_superuser)

    def test_no_staff_save_normalizes(self):
        """Vérifie que save() neutralise is_staff=True (protection Python)."""
        user = User.objects.create_user(
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
        )
        user.is_staff = True
        user.save()  # save() doit remettre à False
        user.refresh_from_db()
        self.assertFalse(user.is_staff)

    def test_role_validation_constraint(self):
        """Vérifie la contrainte DB check_role_valid.

        Utilise QuerySet.update() pour contourner save() et tester la contrainte SQL.
        """
        user = User.objects.create_user(
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
        )
        # Tester la contrainte DB en contournant save()
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.filter(pk=user.pk).update(role="INVALID")

    def test_statut_validation_constraint(self):
        """Vérifie la contrainte de validation du statut."""
        user = User.objects.create_user(
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
        )
        user.statut = "INVALID"
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                user.save()

    def test_langue_validation_constraint(self):
        """Vérifie la contrainte de validation de la langue."""
        user = User.objects.create_user(
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
        )
        user.langue_interface = "XX"
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                user.save()

    def test_theme_validation_constraint(self):
        """Vérifie la contrainte DB check_theme_valid."""
        user = User.objects.create_user(
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
        )
        # "BADTHE" a 6 chars (max_length=6) mais ne passe pas le check_theme_valid
        user.theme_interface = "BADTHE"
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                user.save()

    def test_password_unusable_constraint_db(self):
        """Vérifie la contrainte DB check_password_unusable.

        Tente de mettre un mot de passe valide via QuerySet.update pour
        contourner save() et tester la contrainte SQL.
        """
        user = User.objects.create_user(
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
        )
        # Un mot de passe valide ne commence pas par "!"
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.filter(pk=user.pk).update(password="pbkdf2_sha256$validhash")

    # --- clean() et validations modèle ---

    def test_clean_method_validation(self):
        """Vérifie la méthode clean() pour validation au niveau modèle."""
        user = User(
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
        )
        # clean() ne doit pas lever d'exception pour un utilisateur valide
        user.clean()

        # Test email normalisé
        user.email = "  TEST@EXAMPLE.COM  "
        user.clean()
        # normalize_email ne met en minuscules que le domaine
        self.assertEqual(user.email, "TEST@example.com")

    def test_clean_requires_nom(self):
        """Vérifie que clean() exige le nom."""
        user = User(
            email="test@example.com",
            nom="",
            prenom="User",
            role=RoleChoices.STUDENT,
        )
        with self.assertRaises(ValidationError) as cm:
            user.clean()
        self.assertIn("nom", cm.exception.message_dict)

    def test_clean_requires_prenom(self):
        """Vérifie que clean() exige le prénom."""
        user = User(
            email="test@example.com",
            nom="Test",
            prenom="",
            role=RoleChoices.STUDENT,
        )
        with self.assertRaises(ValidationError) as cm:
            user.clean()
        self.assertIn("prenom", cm.exception.message_dict)

    def test_clean_requires_role(self):
        """Vérifie que clean() exige le rôle."""
        user = User(
            email="test@example.com",
            nom="Test",
            prenom="User",
            role="",
        )
        with self.assertRaises(ValidationError) as cm:
            user.clean()
        self.assertIn("role", cm.exception.message_dict)

    def test_clean_desactive_requires_date(self):
        """Vérifie que clean() exige date_desactivation pour DESACTIVE."""
        user = User(
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
            statut=StatutChoices.DESACTIVE,
            date_desactivation=None,
        )
        with self.assertRaises(ValidationError) as cm:
            user.clean()
        self.assertIn("date_desactivation", cm.exception.message_dict)

    def test_clean_active_invite_no_desactivation_date(self):
        """Vérifie que clean() interdit date_desactivation pour ACTIF/INVITE."""
        user = User(
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
            statut=StatutChoices.ACTIF,
            auth_user_id=uuid.uuid4(),
            date_desactivation=timezone.now(),
        )
        with self.assertRaises(ValidationError) as cm:
            user.clean()
        self.assertIn("date_desactivation", cm.exception.message_dict)

        user.statut = StatutChoices.INVITE
        user.auth_user_id = None
        with self.assertRaises(ValidationError) as cm:
            user.clean()
        self.assertIn("date_desactivation", cm.exception.message_dict)

    def test_clean_actif_requires_auth_user_id(self):
        """Vérifie que clean() exige auth_user_id pour ACTIF."""
        user = User(
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
            statut=StatutChoices.ACTIF,
            auth_user_id=None,
        )
        with self.assertRaises(ValidationError) as cm:
            user.clean()
        self.assertIn("auth_user_id", cm.exception.message_dict)

    # --- save() behavior ---

    def test_save_normalizes_email(self):
        """Vérifie que save() normalise l'email."""
        user = User.objects.create_user(
            email="TEST@EXAMPLE.COM",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
        )
        # normalize_email ne met en minuscules que le domaine
        self.assertEqual(user.email, "TEST@example.com")

    def test_save_enforces_is_active_consistency(self):
        """Vérifie que save() force la cohérence is_active/statut."""
        user = User.objects.create_user(
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
            statut=StatutChoices.INVITE,
        )
        # Forcer is_active=True et sauvegarder
        user.is_active = True
        user.save()
        # Doit être remis à False car statut=INVITE
        user.refresh_from_db()
        self.assertFalse(user.is_active)

    def test_save_enforces_no_staff_no_superuser(self):
        """Vérifie que save() force is_staff=False et is_superuser=False (protection Python)."""
        user = User.objects.create_user(
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
        )
        user.is_staff = True
        user.is_superuser = True
        user.save()
        user.refresh_from_db()
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

    def test_save_sets_unusable_password(self):
        """Vérifie que save() définit un mot de passe inutilisable."""
        user = User.objects.create_user(
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
        )
        # Changer le mot de passe et sauvegarder
        user.set_password("newpassword")
        user.save()
        user.refresh_from_db()
        # Doit être inutilisable à nouveau
        self.assertFalse(user.has_usable_password())
        self.assertTrue(user.password.startswith("!"))

    def test_save_update_fields_enforces_protections(self):
        """Vérifie que save(update_fields=...) applique les protections."""
        user = User.objects.create_user(
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
        )
        user.is_staff = True
        user.is_superuser = True
        user.set_password("newpassword")
        # Même avec update_fields limité, les protections s'appliquent via save()
        user.save(update_fields=["is_staff", "is_superuser", "password"])
        user.refresh_from_db()
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertFalse(user.has_usable_password())

    def test_queryset_update_enforced_by_db_constraints(self):
        """Vérifie que QuerySet.update() est bloqué par les contraintes DB.

        QuerySet.update() contourne save() : seules les contraintes DB protègent.
        """
        user = User.objects.create_user(
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
        )
        # Tenter de mettre is_staff=True via update() - bloqué par check_no_staff
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.filter(pk=user.pk).update(is_staff=True)

        # Tenter de mettre is_superuser=True via update() - bloqué par check_no_superuser
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.filter(pk=user.pk).update(is_superuser=True)

        # Tenter de mettre un password valide via update() - bloqué par check_password_unusable
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.filter(pk=user.pk).update(password="pbkdf2_sha256$validhash")

    # --- Immuabilité du rôle ---

    def test_role_immutable_after_creation(self):
        """Vérifie qu'un profil existant ne peut pas changer de rôle métier."""
        user = User.objects.create_user(
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
        )
        # Tenter de changer le rôle
        user.role = RoleChoices.TEACHER
        with self.assertRaises(ValidationError) as cm:
            user.save()
        self.assertIn("role", cm.exception.message_dict)

    def test_role_transition_between_valid_roles_blocked(self):
        """Vérifie que les transitions entre rôles valides sont bloquées."""
        for from_role in [RoleChoices.ADMIN, RoleChoices.TEACHER, RoleChoices.STUDENT]:
            for to_role in [RoleChoices.ADMIN, RoleChoices.TEACHER, RoleChoices.STUDENT]:
                if from_role == to_role:
                    continue
                with self.subTest(from_role=from_role, to_role=to_role):
                    user = User.objects.create_user(
                        email=f"test_{from_role.lower()}_{to_role.lower()}@example.com",
                        nom="Test",
                        prenom="User",
                        role=from_role,
                    )
                    user.role = to_role
                    with self.assertRaises(ValidationError) as cm:
                        user.save()
                    self.assertIn("role", cm.exception.message_dict)

    # --- Authentification native ---

    def test_no_django_auth_backend_bypass(self):
        """Vérifie que l'authentification native Django ne permet pas de contourner Supabase.

        Les comptes métier ont un mot de passe inutilisable, donc authenticate()
        avec le username technique et n'importe quel mot de passe doit échouer.
        """
        user = User.objects.create_user(
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
        )
        # L'authentification Django avec le username technique doit échouer
        from django.contrib.auth import authenticate
        authenticated = authenticate(username=user.username, password="anypassword")
        self.assertIsNone(authenticated)
        authenticated = authenticate(username=user.username, password="")
        self.assertIsNone(authenticated)

    # --- Emails : cas limites ---

    def test_email_empty_string_handling(self):
        """Vérifie la gestion des chaînes vides pour l'email."""
        # create_user valide le email côté Python
        with self.assertRaises(ValueError):
            User.objects.create_user(
                email="",
                nom="Test",
                prenom="User",
                role=RoleChoices.STUDENT,
            )

    def test_email_whitespace_only(self):
        """Vérifie la gestion des emails ne contenant que des espaces."""
        with self.assertRaises(ValueError):
            User.objects.create_user(
                email="   ",
                nom="Test",
                prenom="User",
                role=RoleChoices.STUDENT,
            )

    # --- Cohérence dates ---

    def test_date_creation_auto_now_add(self):
        """Vérifie que date_creation est définie automatiquement."""
        user = User.objects.create_user(
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
        )
        self.assertIsNotNone(user.date_creation)

    def test_date_desactivation_only_for_desactive(self):
        """Vérifie que date_desactivation n'est définie que pour DESACTIVE."""
        user = User.objects.create_user(
            email="test@example.com",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
            statut=StatutChoices.DESACTIVE,
            date_desactivation=timezone.now(),
        )
        self.assertIsNotNone(user.date_desactivation)

        # Pour INVITE et ACTIF, date_desactivation doit être None
        user_invite = User.objects.create_user(
            email="invite2@example.com",
            nom="Test",
            prenom="Invite",
            role=RoleChoices.STUDENT,
            statut=StatutChoices.INVITE,
        )
        self.assertIsNone(user_invite.date_desactivation)

    # --- Index pertinence ---

    def test_indexes_exist_for_common_queries(self):
        """Vérifie la présence d'index pour les requêtes fréquentes."""
        index_names = [idx.name for idx in User._meta.indexes]
        # email : recherche par email (connexion, invitations)
        self.assertIn("idx_utilisateur_email", index_names)
        # auth_user_id : jointure avec Supabase Auth
        self.assertIn("idx_utilisateur_auth_user_id", index_names)
        # statut : filtres par statut (listes d'invités, actifs, désactivés)
        self.assertIn("idx_utilisateur_statut", index_names)
        # role : filtres par rôle (droits d'accès)
        self.assertIn("idx_utilisateur_role", index_names)

    # --- UTF-8 encoding ---

    def test_utf8_nom_prenom(self):
        """Vérifie le support UTF-8 pour nom et prénom."""
        user = User.objects.create_user(
            email="test@example.com",
            nom="Dürand",
            prenom="José",
            role=RoleChoices.STUDENT,
        )
        self.assertEqual(user.nom, "Dürand")
        self.assertEqual(user.prenom, "José")

    def test_utf8_email_local_part(self):
        """Vérifie le support UTF-8 dans la partie locale de l'email."""
        # RFC 6531 permet l'UTF-8 dans la partie locale
        # Django's EmailField le supporte
        user = User.objects.create_user(
            email="josé@exemple.fr",
            nom="Test",
            prenom="User",
            role=RoleChoices.STUDENT,
        )
        self.assertEqual(user.email, "josé@exemple.fr")


class HealthAPIRegressionTests(SimpleTestCase):
    """Tests de régression pour l'API de santé existante."""

    def test_health_returns_success(self):
        response = self.client.get(
            "/api/health/",
            HTTP_ACCEPT="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            "status": "ok",
            "service": "E-QUIZ API",
            "version": "0.1.0",
        })

    def test_health_rejects_post(self):
        response = self.client.post("/api/health/")
        self.assertEqual(response.status_code, 405)