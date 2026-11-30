"""
Modèle utilisateur personnalisé pour E-QUIZ.

Ce module définit le modèle User compatible avec Supabase Auth,
en s'appuyant sur AbstractUser de Django.

Choix de conception documentés :
- AbstractUser est utilisé comme base pour bénéficier de l'intégration
  native Django (permissions, groupes, admin) tout en personnalisant
  les champs métier.
- Le champ `username` hérité est conservé comme identifiant technique
  interne (USERNAME_FIELD), généré automatiquement (UUID hexadécimal),
  non présenté à l'utilisateur et non utilisé pour la connexion.
- L'adresse `email` n'est PAS définie comme USERNAME_FIELD ni comme
  unique globalement : plusieurs profils historiques désactivés
  peuvent partager la même adresse électronique.
- `auth_user_id` référence l'identité Supabase Auth (UUID). Une
  contrainte de clé étrangère vers `auth.users(id)` sera ajoutée
  ultérieurement via migration SQL directe, avec stratégie de
  conservation du profil historique (ON DELETE SET NULL).
- Les mots de passe Django sont rendus inutilisables via
  `set_unusable_password()` dans le gestionnaire personnalisé.
- Les privilèges `is_superuser` et `is_staff` sont interdits pour
  les comptes métier (contraintes CheckConstraint).
- La cohérence entre `statut` et `is_active` est assurée par
  contraintes de base de données.
"""

import uuid

from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class RoleChoices(models.TextChoices):
    """Rôles métier E-QUIZ."""

    ADMIN = "ADMIN", _("Administrateur")
    TEACHER = "TEACHER", _("Enseignant")
    STUDENT = "STUDENT", _("Étudiant")


class StatutChoices(models.TextChoices):
    """Statuts de profil utilisateur."""

    INVITE = "INVITE", _("Invité")
    ACTIF = "ACTIF", _("Actif")
    DESACTIVE = "DESACTIVE", _("Désactivé")


class LangueChoices(models.TextChoices):
    """Langues d'interface supportées."""

    FR = "FR", _("Français")
    EN = "EN", _("Anglais")
    AR = "AR", _("Arabe")


class ThemeChoices(models.TextChoices):
    """Thèmes d'interface supportés."""

    CLAIR = "CLAIR", _("Clair")
    SOMBRE = "SOMBRE", _("Sombre")


class UserManager(BaseUserManager):
    """
    Gestionnaire personnalisé pour le modèle User.

    Hérite de BaseUserManager pour bénéficier de normalize_email().

    Garantit que :
    - Les comptes créés ont un mot de passe inutilisable.
    - Aucun superutilisateur métier ne peut être créé via create_superuser.
    - Les champs obligatoires sont validés.
    """

    def create_user(
        self,
        email,
        nom,
        prenom,
        role,
        *,
        statut=StatutChoices.INVITE,
        langue_interface=LangueChoices.FR,
        theme_interface=ThemeChoices.CLAIR,
        auth_user_id=None,
        date_desactivation=None,
        **extra_fields,
    ):
        """
        Crée un utilisateur métier standard.

        Args:
            email: Adresse électronique (normalisée en minuscules).
            nom: Nom de famille.
            prenom: Prénom.
            role: Rôle métier (obligatoire, pas de défaut).
            statut: Statut du profil (défaut: INVITE).
            langue_interface: Langue d'interface (défaut: FR).
            theme_interface: Thème d'interface (défaut: CLAIR).
            auth_user_id: UUID Supabase Auth (optionnel).
            date_desactivation: Date de désactivation (optionnel).
            **extra_fields: Champs supplémentaires.

        Returns:
            Instance User créée.

        Raises:
            ValueError: Si email, nom, prenom ou role manquent.
        """
        if not email:
            raise ValueError("L'adresse électronique est obligatoire.")
        # Rejeter les emails ne contenant que des espaces
        if not email.strip():
            raise ValueError("L'adresse électronique ne peut pas être vide.")
        if not nom:
            raise ValueError("Le nom de famille est obligatoire.")
        if not prenom:
            raise ValueError("Le prénom est obligatoire.")
        if not role:
            raise ValueError("Le rôle est obligatoire.")

        email = self.normalize_email(email)

        # Générer un username technique unique (non exposé à l'utilisateur)
        username = uuid.uuid4().hex

        user = self.model(
            username=username,
            email=email,
            nom=nom,
            prenom=prenom,
            role=role,
            statut=statut,
            langue_interface=langue_interface,
            theme_interface=theme_interface,
            auth_user_id=auth_user_id,
            date_desactivation=date_desactivation,
            **extra_fields,
        )

        # Mot de passe inutilisable : Supabase Auth est l'unique authentification
        user.set_unusable_password()

        # Cohérence statut / is_active
        user.is_active = (statut == StatutChoices.ACTIF)

        # Interdiction des privilèges admin Django pour les comptes métier
        user.is_staff = False
        user.is_superuser = False

        user.save(using=self._db)
        return user

    def create_superuser(self, *args, **kwargs):
        """
        Interdit la création de superutilisateur métier.

        L'administration Django n'est pas utilisée pour les comptes E-QUIZ.
        """
        raise NotImplementedError(
            "La création de superutilisateur n'est pas supportée pour les "
            "comptes métier E-QUIZ. L'authentification est déléguée à Supabase Auth."
        )


class User(AbstractUser):
    """
    Modèle utilisateur personnalisé E-QUIZ.

    Hérite d'AbstractUser pour conserver l'intégration Django
    (permissions, groupes, admin) tout en redéfinissant les champs métier.

    Table PostgreSQL : `utilisateur`
    """

    # Clé primaire UUID
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        verbose_name=_("Identifiant unique"),
    )

    # Identifiant technique interne (USERNAME_FIELD)
    # Généré automatiquement, non éditable, non exposé à l'utilisateur
    username = models.CharField(
        max_length=32,
        unique=True,
        editable=False,
        verbose_name=_("Identifiant technique"),
        help_text=_("Identifiant technique généré automatiquement (UUID hex)."),
    )

    # Identifiant Supabase Auth (nullable, unique quand renseigné)
    auth_user_id = models.UUIDField(
        unique=True,
        null=True,
        blank=True,
        verbose_name=_("Identifiant Supabase Auth"),
        help_text=_("UUID de l'utilisateur dans Supabase Auth."),
    )

    # Champs métier : nom / prénom (remplacent first_name / last_name)
    nom = models.CharField(
        max_length=150,
        verbose_name=_("Nom de famille"),
        help_text=_("Nom de famille de l'utilisateur."),
    )

    prenom = models.CharField(
        max_length=150,
        verbose_name=_("Prénom"),
        help_text=_("Prénom de l'utilisateur."),
    )

    # Email : obligatoire, normalisé, pas unique globalement
    email = models.EmailField(
        max_length=254,
        verbose_name=_("Adresse électronique"),
        help_text=_("Adresse électronique (non unique globalement)."),
    )

    # Rôle métier : obligatoire, pas de défaut
    role = models.CharField(
        max_length=10,
        choices=RoleChoices.choices,
        verbose_name=_("Rôle"),
        help_text=_("Rôle métier : ADMIN, TEACHER ou STUDENT."),
    )

    # Statut du profil
    statut = models.CharField(
        max_length=10,
        choices=StatutChoices.choices,
        default=StatutChoices.INVITE,
        verbose_name=_("Statut"),
        help_text=_("Statut du profil : INVITE, ACTIF ou DESACTIVE."),
    )

    # Langue d'interface
    langue_interface = models.CharField(
        max_length=2,
        choices=LangueChoices.choices,
        default=LangueChoices.FR,
        verbose_name=_("Langue d'interface"),
        help_text=_("Langue d'affichage : FR, EN ou AR."),
    )

    # Thème d'interface
    theme_interface = models.CharField(
        max_length=6,
        choices=ThemeChoices.choices,
        default=ThemeChoices.CLAIR,
        verbose_name=_("Thème d'interface"),
        help_text=_("Thème visuel : CLAIR ou SOMBRE."),
    )

    # Dates
    date_creation = models.DateTimeField(
        default=timezone.now,
        verbose_name=_("Date de création"),
        help_text=_("Date de création du profil."),
    )

    date_desactivation = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name=_("Date de désactivation"),
        help_text=_("Date de désactivation du profil (si applicable)."),
    )

    # Champs hérités d'AbstractUser conservés mais non utilisés pour l'auth métier :
    # - first_name / last_name : redondants avec prenom / nom (laissés pour compatibilité)
    # - date_joined : redondant avec date_creation (laissé pour compatibilité)
    # - is_active : géré par cohérence avec statut (contrainte DB)
    # - is_staff / is_superuser : forcés à False (contraintes DB)
    # - password : inutilisable (géré par UserManager)
    # - groups / user_permissions : conservés pour autorisations Django si besoin

    objects = UserManager()

    USERNAME_FIELD = "username"
    REQUIRED_FIELDS = ["email", "nom", "prenom", "role"]

    # Alias pour accès via User.Role, User.Statut, etc. (usage dans permissions, tests, etc.)
    Role = RoleChoices
    Statut = StatutChoices
    Langue = LangueChoices
    Theme = ThemeChoices

    class Meta:
        db_table = "utilisateur"
        verbose_name = _("Utilisateur")
        verbose_name_plural = _("Utilisateurs")
        constraints = [
            # Unicité conditionnelle de l'email pour profils INVITE et ACTIF (insensible à la casse)
            # Utilise Lower(email) pour une comparaison insensible à la casse au niveau PostgreSQL
            models.UniqueConstraint(
                Lower("email"),
                condition=Q(statut__in=[StatutChoices.INVITE, StatutChoices.ACTIF]),
                name="unique_email_active_invite_ci",
                violation_error_message=_(
                    "Un profil actif ou invité avec cette adresse électronique existe déjà."
                ),
            ),
            # Unicité de auth_user_id quand renseigné (déjà par unique=True sur le champ)
            # Cohérence : profil ACTIF => auth_user_id obligatoire
            models.CheckConstraint(
                check=~models.Q(statut=StatutChoices.ACTIF) | models.Q(auth_user_id__isnull=False),
                name="check_actif_requires_auth_user_id",
                violation_error_message=_(
                    "Un profil ACTIF doit être lié à un identifiant Supabase Auth."
                ),
            ),
            # Cohérence : statut DESACTIVE => date_desactivation obligatoire
            models.CheckConstraint(
                check=~models.Q(statut=StatutChoices.DESACTIVE) | models.Q(date_desactivation__isnull=False),
                name="check_desactive_requires_date",
                violation_error_message=_(
                    "Un profil DÉSACTIVÉ doit avoir une date de désactivation."
                ),
            ),
            # Cohérence : statut INVITE ou ACTIF => date_desactivation doit être NULL
            models.CheckConstraint(
                check=~models.Q(statut__in=[StatutChoices.INVITE, StatutChoices.ACTIF]) | models.Q(date_desactivation__isnull=True),
                name="check_active_invite_no_desactivation_date",
                violation_error_message=_(
                    "Un profil ACTIF ou INVITÉ ne peut pas avoir de date de désactivation."
                ),
            ),
            # Cohérence : is_active == True <=> statut == ACTIF
            models.CheckConstraint(
                check=(
                    (models.Q(is_active=True) & models.Q(statut=StatutChoices.ACTIF)) |
                    (models.Q(is_active=False) & ~models.Q(statut=StatutChoices.ACTIF))
                ),
                name="check_is_active_consistent_with_statut",
                violation_error_message=_(
                    "Incohérence entre is_active et statut : is_active doit être True "
                    "si et seulement si statut est ACTIF."
                ),
            ),
            # Interdiction is_superuser pour comptes métier
            models.CheckConstraint(
                check=models.Q(is_superuser=False),
                name="check_no_superuser",
                violation_error_message=_(
                    "Les comptes métier ne peuvent pas être superutilisateurs Django."
                ),
            ),
            # Interdiction is_staff pour comptes métier
            models.CheckConstraint(
                check=models.Q(is_staff=False),
                name="check_no_staff",
                violation_error_message=_(
                    "Les comptes métier ne peuvent pas avoir le privilège staff Django."
                ),
            ),
            # Validation des valeurs de rôle (redondant avec choices mais au niveau DB)
            models.CheckConstraint(
                check=models.Q(role__in=RoleChoices.values),
                name="check_role_valid",
                violation_error_message=_("Rôle invalide."),
            ),
            # Validation des valeurs de statut
            models.CheckConstraint(
                check=models.Q(statut__in=StatutChoices.values),
                name="check_statut_valid",
                violation_error_message=_("Statut invalide."),
            ),
            # Validation des valeurs de langue
            models.CheckConstraint(
                check=models.Q(langue_interface__in=LangueChoices.values),
                name="check_langue_valid",
                violation_error_message=_("Langue d'interface invalide."),
            ),
            # Validation des valeurs de thème
            models.CheckConstraint(
                check=models.Q(theme_interface__in=ThemeChoices.values),
                name="check_theme_valid",
                violation_error_message=_("Thème d'interface invalide."),
            ),
            # Mot de passe inutilisable : doit commencer par "!" (format Django unusable password)
            models.CheckConstraint(
                check=models.Q(password__startswith="!"),
                name="check_password_unusable",
                violation_error_message=_("Les comptes métier doivent avoir un mot de passe inutilisable."),
            ),
        ]
        indexes = [
            models.Index(fields=["email"], name="idx_utilisateur_email"),
            models.Index(fields=["auth_user_id"], name="idx_utilisateur_auth_user_id"),
            models.Index(fields=["statut"], name="idx_utilisateur_statut"),
            models.Index(fields=["role"], name="idx_utilisateur_role"),
        ]

    def __str__(self):
        return f"{self.prenom} {self.nom} ({self.email})"

    def clean(self):
        """
        Validation au niveau modèle (complémentaire aux contraintes DB).

        Note : Cette méthode ne protège pas les écritures directes en base
        (bulk_create, requêtes SQL brutes, migrations). Les contraintes
        de base de données sont la garantie réelle d'intégrité.
        """
        super().clean()

        # Normalisation de l'email
        if self.email:
            self.email = self.__class__.objects.normalize_email(self.email)

        # Validation champs obligatoires
        if not self.nom:
            raise ValidationError({"nom": _("Le nom de famille est obligatoire.")})
        if not self.prenom:
            raise ValidationError({"prenom": _("Le prénom est obligatoire.")})
        if not self.role:
            raise ValidationError({"role": _("Le rôle est obligatoire.")})

        # Cohérence statut / date_desactivation
        if self.statut == StatutChoices.DESACTIVE and not self.date_desactivation:
            raise ValidationError({
                "date_desactivation": _(
                    "Une date de désactivation est requise pour un profil DÉSACTIVÉ."
                )
            })
        if self.statut in [StatutChoices.INVITE, StatutChoices.ACTIF] and self.date_desactivation:
            raise ValidationError({
                "date_desactivation": _(
                    "Un profil ACTIF ou INVITÉ ne peut pas avoir de date de désactivation."
                )
            })

        # Cohérence ACTIF / auth_user_id
        if self.statut == StatutChoices.ACTIF and not self.auth_user_id:
            raise ValidationError({
                "auth_user_id": _(
                    "Un profil ACTIF doit être lié à un identifiant Supabase Auth."
                )
            })

    def save(self, *args, **kwargs):
        """
        Sauvegarde avec normalisation et cohérence automatique.

        Note : Les contraintes de base de données restent la protection finale.
        """
        # Immutabilité du rôle métier : interdire le changement de rôle sur un profil existant
        if self.pk is not None:
            original = User.objects.filter(pk=self.pk).only("role").first()
            if original and original.role != self.role:
                raise ValidationError({
                    "role": _("Le rôle métier est immuable après création du profil.")
                })

        # Normalisation email
        if self.email:
            self.email = self.__class__.objects.normalize_email(self.email)

        # Cohérence is_active / statut
        self.is_active = (self.statut == StatutChoices.ACTIF)

        # Interdiction privilèges admin Django
        self.is_staff = False
        self.is_superuser = False

        # Mot de passe inutilisable TOUJOURS forcé pour les comptes métier
        # Supabase Auth est l'unique authentification
        self.set_unusable_password()

        super().save(*args, **kwargs)

    @property
    def nom_complet(self):
        """Retourne le nom complet (prénom + nom)."""
        return f"{self.prenom} {self.nom}"

    # Pour compatibilité avec AbstractUser qui attend first_name / last_name
    @property
    def first_name(self):
        return self.prenom

    @first_name.setter
    def first_name(self, value):
        self.prenom = value

    @property
    def last_name(self):
        return self.nom

    @last_name.setter
    def last_name(self, value):
        self.nom = value

    @property
    def date_joined(self):
        return self.date_creation

    @date_joined.setter
    def date_joined(self, value):
        self.date_creation = value