"""Academic organization; accounts remain managed by accounts.User."""
import uuid
from django.conf import settings
from django.db import models
from django.db.models import Q, F
from django.db.models.functions import Lower
from django.utils import timezone


class FastQuestion(models.Model):
    """Private validated reserve; never registered in public serializers/admin."""
    id = models.CharField(max_length=64, primary_key=True)
    document = models.ForeignKey('Document', on_delete=models.CASCADE)
    fingerprint = models.CharField(max_length=64)
    policy = models.CharField(max_length=64)
    record = models.JSONField()
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [models.Index(fields=['document', 'fingerprint', 'policy'], name='fast_source_policy_idx')]


class FastProviderCooldown(models.Model):
    provider = models.CharField(max_length=40, primary_key=True)
    until = models.DateTimeField()


class FastScope(models.Model):
    """Durable demand/cooldown, shared by workers rather than browser sessions."""
    document = models.OneToOneField('Document', on_delete=models.CASCADE, primary_key=True)
    next_run = models.DateTimeField(default=timezone.now)
    lease_until = models.DateTimeField(null=True)
    failures = models.PositiveIntegerField(default=0)
    demand = models.PositiveIntegerField(default=0)
    targets = models.JSONField(default=dict)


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


class QuizAttempt(models.Model):
    """Immutable generated questions and source snapshots; one terminal outcome."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    module = models.ForeignKey(Module, on_delete=models.PROTECT)
    session_id = models.CharField(max_length=64)
    lease_hash = models.CharField(max_length=64)
    state = models.CharField(max_length=10, choices=[('ACTIVE','Active'),('SUBMITTED','Submitted'),('CANCELLED','Cancelled')], default='ACTIVE')
    configuration = models.JSONField()
    questions = models.JSONField()
    answers = models.JSONField(default=list)
    correct_count = models.PositiveSmallIntegerField(null=True)
    created_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True)

    class Meta:
        db_table = 'quiz_attempt'
        indexes = [models.Index(fields=['student','-created_at'], name='quiz_student_history_idx')]
        constraints = [models.CheckConstraint(condition=(Q(state='ACTIVE', ended_at__isnull=True, correct_count__isnull=True) | Q(state='CANCELLED', ended_at__isnull=False, correct_count__isnull=True) | Q(state='SUBMITTED', ended_at__isnull=False, correct_count__isnull=False, correct_count__lte=30)), name='quiz_attempt_state_valid')]


class SiteReport(models.Model):
    """Technical or pedagogical report; only site administration reviews it."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='site_reports')
    attempt = models.ForeignKey(QuizAttempt, on_delete=models.PROTECT, null=True, blank=True)
    question_index = models.PositiveSmallIntegerField(null=True, blank=True)
    reason = models.CharField(max_length=24, choices=[(v,v) for v in ('ANSWER','AMBIGUITY','NOTATION','MULTIPLE','SOURCE','EXPLANATION','TECHNICAL','OTHER')])
    comment = models.CharField(max_length=2000, blank=True)
    status = models.CharField(max_length=16, default='NEW', choices=[(v,v) for v in ('NEW','IN_PROGRESS','RESOLVED','DISMISSED')])
    admin_comment = models.CharField(max_length=2000, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    resolved_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name='reviewed_site_reports')

    class Meta:
        db_table = 'site_report'
        indexes = [models.Index(fields=['status','-created_at'], name='site_report_status_idx')]
        constraints = [
            models.CheckConstraint(condition=(Q(attempt__isnull=True, question_index__isnull=True, reason__in=['TECHNICAL','OTHER']) | Q(attempt__isnull=False, question_index__isnull=False, question_index__lt=30, reason__in=['ANSWER','AMBIGUITY','NOTATION','MULTIPLE','SOURCE','EXPLANATION','OTHER'])), name='site_report_context_valid'),
            models.UniqueConstraint(fields=['reporter','attempt','question_index','reason'], condition=Q(attempt__isnull=False), name='site_report_question_unique'),
            models.CheckConstraint(condition=Q(status__in=['NEW','IN_PROGRESS','RESOLVED','DISMISSED']), name='site_report_status_valid'),
        ]


class FastAssignment(models.Model):
    """Teacher-owned immutable snapshot after publication."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    module = models.ForeignKey(Module, on_delete=models.PROTECT)
    title = models.CharField(max_length=180)
    config = models.JSONField()
    questions = models.JSONField()
    due_at = models.DateTimeField()
    published = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)


class FastAssignmentSubmission(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    assignment = models.ForeignKey(FastAssignment, on_delete=models.PROTECT)
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    answers = models.JSONField()
    score = models.PositiveSmallIntegerField()
    submitted_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints=[models.UniqueConstraint(fields=['assignment','student'],name='fast_assignment_one_submission')]
