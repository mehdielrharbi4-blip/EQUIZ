import uuid
import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models
from django.db.models import Q, F
from django.db.models.functions import Lower


class Migration(migrations.Migration):
    initial = True
    dependencies = [migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(name="AnneeUniversitaire", fields=[
            ("id", models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, serialize=False)),
            ("debut", models.PositiveSmallIntegerField(unique=True)),
        ], options={"db_table": "annee_universitaire", "constraints": [models.CheckConstraint(condition=Q(debut__gte=1900, debut__lte=2200), name="annee_debut_valide")]}),
        migrations.CreateModel(name="Cursus", fields=[
            ("id", models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, serialize=False)),
            ("nom", models.CharField(max_length=100)),
        ], options={"db_table": "cursus", "constraints": [models.UniqueConstraint(Lower("nom"), name="cursus_nom_unique_ci")]}),
        migrations.CreateModel(name="Promotion", fields=[
            ("id", models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, serialize=False)),
            ("annee", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="academics.anneeuniversitaire")),
            ("cursus", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="academics.cursus")),
            ("niveau", models.CharField(max_length=30)),
            ("annee_diplomation", models.PositiveSmallIntegerField()),
            ("date_archivage", models.DateTimeField(null=True, blank=True)),
        ], options={"db_table": "promotion", "constraints": [
            models.UniqueConstraint(fields=["annee", "cursus", "niveau"], name="promotion_espace_unique"),
            models.CheckConstraint(condition=Q(annee_diplomation__gte=1901, annee_diplomation__lte=2201), name="promotion_diplome_valide"),
        ]}),
        migrations.CreateModel(name="AffectationEtudiant", fields=[
            ("id", models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, serialize=False)),
            ("etudiant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="affectations_etudiant", to=settings.AUTH_USER_MODEL)),
            ("promotion", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="affectations", to="academics.promotion")),
            ("debut", models.DateTimeField(default=django.utils.timezone.now)),
            ("fin", models.DateTimeField(null=True, blank=True)),
        ], options={"db_table": "affectation_etudiant", "constraints": [
            models.UniqueConstraint(fields=["etudiant"], condition=Q(fin__isnull=True), name="etudiant_une_affectation_active"),
            models.CheckConstraint(condition=Q(fin__isnull=True) | Q(fin__gte=F("debut")), name="affectation_dates_valides"),
        ]}),
        migrations.CreateModel(name="AutorisationEnseignant", fields=[
            ("id", models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, serialize=False)),
            ("enseignant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="autorisations_enseignant", to=settings.AUTH_USER_MODEL)),
            ("promotion", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="autorisations", to="academics.promotion")),
            ("debut", models.DateTimeField(default=django.utils.timezone.now)),
            ("fin", models.DateTimeField(null=True, blank=True)),
        ], options={"db_table": "autorisation_enseignant", "constraints": [
            models.UniqueConstraint(fields=["enseignant", "promotion"], condition=Q(fin__isnull=True), name="enseignant_promotion_active_unique"),
            models.CheckConstraint(condition=Q(fin__isnull=True) | Q(fin__gte=F("debut")), name="autorisation_dates_valides"),
        ]}),
    ]
