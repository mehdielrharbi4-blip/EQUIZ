"""Academic organization; accounts remain managed by accounts.User."""
import uuid
from django.conf import settings
from django.db import models
from django.db.models import Q, F
from django.db.models.functions import Lower
from django.utils import timezone


class AnneeUniversitaire(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    debut = models.PositiveSmallIntegerField(unique=True)

    class Meta:
        db_table = "annee_universitaire"
        constraints = [models.CheckConstraint(condition=Q(debut__gte=1900, debut__lte=2200), name="annee_debut_valide")]


class Cursus(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    nom = models.CharField(max_length=100)

    class Meta:
        db_table = "cursus"
        constraints = [models.UniqueConstraint(Lower("nom"), name="cursus_nom_unique_ci")]


class Promotion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    annee = models.ForeignKey(AnneeUniversitaire, on_delete=models.PROTECT)
    cursus = models.ForeignKey(Cursus, on_delete=models.PROTECT)
    niveau = models.CharField(max_length=30)
    annee_diplomation = models.PositiveSmallIntegerField()
    date_archivage = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "promotion"
        constraints = [
            models.UniqueConstraint(fields=["annee", "cursus", "niveau"], name="promotion_espace_unique"),
            models.CheckConstraint(condition=Q(annee_diplomation__gte=1901, annee_diplomation__lte=2201), name="promotion_diplome_valide"),
        ]


class AffectationEtudiant(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    etudiant = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="affectations_etudiant")
    promotion = models.ForeignKey(Promotion, on_delete=models.PROTECT, related_name="affectations")
    debut = models.DateTimeField(default=timezone.now)
    fin = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "affectation_etudiant"
        constraints = [
            models.UniqueConstraint(fields=["etudiant"], condition=Q(fin__isnull=True), name="etudiant_une_affectation_active"),
            models.CheckConstraint(condition=Q(fin__isnull=True) | Q(fin__gte=F("debut")), name="affectation_dates_valides"),
        ]


class AutorisationEnseignant(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    enseignant = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="autorisations_enseignant")
    promotion = models.ForeignKey(Promotion, on_delete=models.PROTECT, related_name="autorisations")
    debut = models.DateTimeField(default=timezone.now)
    fin = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "autorisation_enseignant"
        constraints = [
            models.UniqueConstraint(fields=["enseignant", "promotion"], condition=Q(fin__isnull=True), name="enseignant_promotion_active_unique"),
            models.CheckConstraint(condition=Q(fin__isnull=True) | Q(fin__gte=F("debut")), name="autorisation_dates_valides"),
        ]


class Module(models.Model):
    """One module owned by a teacher in one promotion."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    titre = models.CharField(max_length=180)
    code = models.CharField(max_length=64)
    icone = models.CharField(max_length=16)
    # Pedagogical orientation IDs, never the student response format.
    types_autorises = models.JSONField(default=list)
    enseignant = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="modules_enseignes")
    promotion = models.ForeignKey(Promotion, on_delete=models.PROTECT, related_name="modules")
    date_creation = models.DateTimeField(default=timezone.now)
    date_archivage = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "module_pedagogique"
        constraints = [
            models.UniqueConstraint(Lower("code"), name="module_code_unique_ci"),
            models.CheckConstraint(condition=~Q(titre="") & ~Q(code=""), name="module_non_vide"),
        ]


class Chapitre(models.Model):
    """Course support metadata; file deposit will be introduced in C."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    module = models.ForeignKey(Module, on_delete=models.PROTECT, related_name="chapitres")
    titre = models.CharField(max_length=180)
    date_creation = models.DateTimeField(default=timezone.now)
    date_archivage = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "chapitre"
        constraints = [
            models.CheckConstraint(condition=~Q(titre=""), name="chapitre_titre_non_vide"),
        ]


class Document(models.Model):
    """Private PDF, with extracted text indexed by original page number."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    chapitre = models.ForeignKey(Chapitre, on_delete=models.PROTECT, related_name="documents")
    nom = models.CharField(max_length=180)
    taille = models.PositiveIntegerField()
    empreinte = models.CharField(max_length=64)
    pages = models.JSONField(default=list)
    extraction = models.CharField(max_length=12, choices=[("PRET", "Ready"), ("PARTIEL", "Partial"), ("SCAN", "Scan")])
    date_creation = models.DateTimeField(default=timezone.now)
    date_archivage = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "document_pedagogique"
        constraints = [models.CheckConstraint(condition=Q(taille__gt=0, taille__lte=20*1024*1024), name="document_taille_valide")]
