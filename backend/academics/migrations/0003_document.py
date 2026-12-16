import uuid
import django.db.models.deletion
import django.utils.timezone
from django.db import migrations, models
from django.db.models import Q


class Migration(migrations.Migration):
    dependencies = [("academics", "0002_module_chapitre")]
    operations = [migrations.CreateModel(
        name="Document",
        fields=[
            ("id", models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, serialize=False)),
            ("chapitre", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="documents", to="academics.chapitre")),
            ("nom", models.CharField(max_length=180)),
            ("taille", models.PositiveIntegerField()),
            ("empreinte", models.CharField(max_length=64)),
            ("pages", models.JSONField(default=list)),
            ("extraction", models.CharField(max_length=12, choices=[("PRET", "Ready"), ("PARTIEL", "Partial"), ("SCAN", "Scan")])),
            ("date_creation", models.DateTimeField(default=django.utils.timezone.now)),
            ("date_archivage", models.DateTimeField(null=True, blank=True)),
        ],
        options={"db_table": "document_pedagogique", "constraints": [models.CheckConstraint(condition=Q(taille__gt=0, taille__lte=20*1024*1024), name="document_taille_valide")]},
    )]
