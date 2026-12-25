# backend/academics/migrations/0018_rag_index_chunks_and_jobs.py
"""Migration 0018 : RAG — DocumentChunk, GenerationJob, élargissement de Document.extraction."""
import uuid
import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models
from django.db.models import Q

def convert_extraction_values(apps, schema_editor):
    Document = apps.get_model("academics", "Document")
    Document.objects.filter(extraction="PRET").update(extraction="READY")
    Document.objects.filter(extraction="PARTIEL").update(extraction="READY")
    Document.objects.filter(extraction="SCAN").update(extraction="NO_TEXT")

def reverse_convert_extraction_values(apps, schema_editor):
    Document = apps.get_model("academics", "Document")
    Document.objects.filter(extraction="READY").update(extraction="PRET")
    Document.objects.filter(extraction="NO_TEXT").update(extraction="SCAN")

def restrict_new_tables(apps, editor):
    if editor.connection.vendor != "postgresql":
        return
    DocumentChunk = apps.get_model("academics", "DocumentChunk")
    GenerationJob = apps.get_model("academics", "GenerationJob")
    models_to_protect = [DocumentChunk, GenerationJob]
    with editor.connection.cursor() as cursor:
        cursor.execute("SELECT rolname FROM pg_roles WHERE rolname IN ('anon','authenticated','service_role','equiz_app')")
        roles = {row[0] for row in cursor.fetchall()}
        quote = editor.quote_name
        for model in models_to_protect:
            table = f"public.{quote(model._meta.db_table)}"
            cursor.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            cursor.execute(f"REVOKE ALL ON TABLE {table} FROM PUBLIC")
            for role in roles - {"equiz_app"}:
                cursor.execute(f"REVOKE ALL ON TABLE {table} FROM {quote(role)}")
            if "equiz_app" in roles:
                cursor.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE {table} TO equiz_app")
                cursor.execute(f"CREATE POLICY equiz_backend_only ON {table} TO equiz_app USING (true) WITH CHECK (true)")

class Migration(migrations.Migration):
    dependencies = [("academics", "0017_bank_private_tables"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.AlterField(model_name="document", name="extraction", field=models.CharField(
            max_length=16, choices=[("PENDING","En attente"),("READY","Prête"),("NO_TEXT","Sans texte"),("FAILED","Échec")], default="PENDING")),
        migrations.RunPython(convert_extraction_values, reverse_convert_extraction_values),
        migrations.CreateModel(name="DocumentChunk", fields=[
            ("id", models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, serialize=False)),
            ("idx", models.PositiveIntegerField()),
            ("page_start", models.PositiveIntegerField()),
            ("page_end", models.PositiveIntegerField()),
            ("text", models.TextField()),
            ("text_hash", models.CharField(max_length=64)),
            ("embedding", models.JSONField(default=list)),
            ("embed_model", models.CharField(max_length=64)),
            ("created_at", models.DateTimeField(default=django.utils.timezone.now)),
            ("document", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="chunks", to="academics.document")),
        ], options={"db_table": "document_chunk", "constraints": [
            models.UniqueConstraint(fields=["document","idx"], name="document_chunk_document_idx"),
            models.UniqueConstraint(fields=["document","text_hash"], name="document_chunk_document_hash"),
            models.CheckConstraint(condition=Q(page_start__gte=1, page_end__gte=models.F("page_start")), name="document_chunk_pages_valides"),
        ], "indexes": [models.Index(fields=["document","idx"], name="doc_chunk_doc_idx")]}),
        migrations.CreateModel(name="GenerationJob", fields=[
            ("id", models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, serialize=False)),
            ("status", models.CharField(max_length=16, choices=[("QUEUED","En file"),("RUNNING","En cours"),("DONE","Terminé"),("FAILED","Échec"),("CANCELLED","Annulé")], default="QUEUED")),
            ("requested_count", models.PositiveSmallIntegerField()),
            ("difficulty", models.CharField(max_length=8)),
            ("orientation", models.CharField(max_length=32)),
            ("language", models.CharField(max_length=8, default="fr")),
            ("instructions", models.CharField(max_length=300, blank=True, default="")),
            ("seed", models.PositiveIntegerField()),
            ("model", models.CharField(max_length=64)),
            ("progress", models.JSONField(default=dict)),
            ("drafts", models.JSONField(default=list)),
            ("warnings", models.JSONField(default=list)),
            ("error", models.TextField(blank=True, default="")),
            ("created_at", models.DateTimeField(default=django.utils.timezone.now)),
            ("started_at", models.DateTimeField(null=True, blank=True)),
            ("finished_at", models.DateTimeField(null=True, blank=True)),
            ("owner", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="generation_jobs", to=settings.AUTH_USER_MODEL)),
            ("module", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="generation_jobs", to="academics.module")),
            ("chapter", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="generation_jobs", to="academics.chapitre")),
        ], options={"db_table": "generation_job", "constraints": [
            models.CheckConstraint(condition=Q(requested_count__gte=1, requested_count__lte=20), name="generation_job_count_valid"),
        ], "indexes": [
            models.Index(fields=["owner","status"], name="gen_job_owner_stat"),
            models.Index(fields=["owner","-created_at"], name="gen_job_owner_created"),
        ]}),
        migrations.RunPython(restrict_new_tables, migrations.RunPython.noop),
    ]
