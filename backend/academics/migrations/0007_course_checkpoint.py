"""Separate resumable intermediate blocks from the final published payload."""
from django.db import migrations


def install(apps, schema_editor):
    if schema_editor.connection.vendor == 'postgresql':
        with schema_editor.connection.cursor() as cur:
            cur.execute("""ALTER TABLE equiz_rag.course_knowledge
                ADD COLUMN checkpoint jsonb,
                ADD CONSTRAINT course_checkpoint_array CHECK (
                    checkpoint IS NULL OR
                    (state <> 'READY' AND jsonb_typeof(checkpoint) = 'array')
                )""")


def uninstall(apps, schema_editor):
    if schema_editor.connection.vendor == 'postgresql':
        with schema_editor.connection.cursor() as cur:
            cur.execute("ALTER TABLE equiz_rag.course_knowledge DROP COLUMN checkpoint")


class Migration(migrations.Migration):
    dependencies = [('academics', '0006_course_knowledge')]
    operations = [migrations.RunPython(install, uninstall)]
