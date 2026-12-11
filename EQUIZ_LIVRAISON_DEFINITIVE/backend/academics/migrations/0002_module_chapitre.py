import uuid
import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models
from django.db.models import Q
from django.db.models.functions import Lower


class Migration(migrations.Migration):
    dependencies = [
        ("academics", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(
            name="Module",
            fields=[
                ("id", models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, serialize=False)),
                ("titre", models.CharField(max_length=180)),
                ("code", models.CharField(max_length=64)),
                ("icone", models.CharField(max_length=16)),
                ("types_autorises", models.JSONField(default=list)),
                ("enseignant", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="modules_enseignes", to=settings.AUTH_USER_MODEL)),
                ("promotion", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="modules", to="academics.promotion")),
                ("date_creation", models.DateTimeField(default=django.utils.timezone.now)),
                ("date_archivage", models.DateTimeField(blank=True, null=True)),
            ],
            options={"db_table": "module_pedagogique", "constraints": [
                models.UniqueConstraint(Lower("code"), name="module_code_unique_ci"),
                models.CheckConstraint(condition=~Q(titre="") & ~Q(code=""), name="module_non_vide"),
            ]},
        ),
        migrations.CreateModel(
            name="Chapitre",
            fields=[
                ("id", models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, serialize=False)),
                ("module", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="chapitres", to="academics.module")),
                ("titre", models.CharField(max_length=180)),
                ("date_creation", models.DateTimeField(default=django.utils.timezone.now)),
                ("date_archivage", models.DateTimeField(blank=True, null=True)),
            ],
            options={"db_table": "chapitre", "constraints": [
                models.CheckConstraint(condition=~Q(titre=""), name="chapitre_titre_non_vide"),
            ]},
        ),
    ]
