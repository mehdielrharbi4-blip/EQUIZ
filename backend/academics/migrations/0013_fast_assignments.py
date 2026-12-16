import uuid
import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models

def private(apps, editor):
    if editor.connection.vendor!='postgresql':return
    for table in ('academics_fastassignment','academics_fastassignmentsubmission'):
        editor.execute(f'ALTER TABLE {table} ENABLE ROW LEVEL SECURITY')
        editor.execute(f'REVOKE ALL ON {table} FROM PUBLIC')
        editor.execute(f"""DO $guard$ DECLARE r text; BEGIN
          FOREACH r IN ARRAY ARRAY['anon','authenticated','service_role'] LOOP
            IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname=r) THEN
              EXECUTE 'REVOKE ALL ON {table} FROM ' || quote_ident(r);
            END IF;
          END LOOP;
          IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='equiz_app') THEN
            GRANT SELECT,INSERT,UPDATE,DELETE ON {table} TO equiz_app;
            CREATE POLICY fast_backend_only ON {table} TO equiz_app USING (true) WITH CHECK (true);
          END IF;
        END $guard$""")

class Migration(migrations.Migration):
    dependencies=[('academics','0012_fastscope_targets'),migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations=[migrations.CreateModel(name='FastAssignment',fields=[('id',models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False,serialize=False)),('module',models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to='academics.module')),('title',models.CharField(max_length=180)),('config',models.JSONField()),('questions',models.JSONField()),('due_at',models.DateTimeField()),('published',models.BooleanField(default=False)),('created_at',models.DateTimeField(default=django.utils.timezone.now))]),
    migrations.CreateModel(name='FastAssignmentSubmission',fields=[('id',models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False,serialize=False)),('assignment',models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to='academics.fastassignment')),('student',models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),('answers',models.JSONField()),('score',models.PositiveSmallIntegerField()),('submitted_at',models.DateTimeField(default=django.utils.timezone.now))],options={'constraints':[models.UniqueConstraint(fields=['assignment','student'],name='fast_assignment_one_submission')]}),migrations.RunPython(private,migrations.RunPython.noop)]
