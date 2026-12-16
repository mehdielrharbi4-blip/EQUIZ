import uuid
import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models
from django.db.models import Q


def protect(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql':
        return
    with schema_editor.connection.cursor() as cur:
        cur.execute('''ALTER TABLE public.site_report ENABLE ROW LEVEL SECURITY;
        REVOKE ALL ON public.site_report FROM PUBLIC;
        DO $rights$ DECLARE r text; BEGIN
          FOREACH r IN ARRAY ARRAY['anon','authenticated','service_role'] LOOP
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname=r) THEN
              EXECUTE format('REVOKE ALL ON public.site_report FROM %I',r);
            END IF;
          END LOOP;
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='equiz_app') THEN
            GRANT SELECT, INSERT, UPDATE ON public.site_report TO equiz_app;
            CREATE POLICY backend_site_report ON public.site_report TO equiz_app USING (true) WITH CHECK (true);
          END IF;
        END; $rights$;''')


class Migration(migrations.Migration):
    dependencies = [('academics','0008_hybrid_reserve'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [migrations.CreateModel(name='SiteReport', fields=[
        ('id',models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, serialize=False)),
        ('question_index',models.PositiveSmallIntegerField(null=True, blank=True)),
        ('reason',models.CharField(max_length=24, choices=[(v,v) for v in ('ANSWER','AMBIGUITY','NOTATION','MULTIPLE','SOURCE','EXPLANATION','TECHNICAL','OTHER')])),
        ('comment',models.CharField(max_length=2000, blank=True)),
        ('status',models.CharField(max_length=16, default='NEW', choices=[(v,v) for v in ('NEW','IN_PROGRESS','RESOLVED','DISMISSED')])),
        ('admin_comment',models.CharField(max_length=2000, blank=True)),
        ('created_at',models.DateTimeField(default=django.utils.timezone.now)),
        ('resolved_at',models.DateTimeField(null=True, blank=True)),
        ('reporter',models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL, related_name='site_reports')),
        ('reviewed_by',models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL, null=True, blank=True, related_name='reviewed_site_reports')),
        ('attempt',models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='academics.quizattempt', null=True, blank=True)),
    ], options={'db_table':'site_report', 'indexes':[models.Index(fields=['status','-created_at'], name='site_report_status_idx')], 'constraints':[
        models.CheckConstraint(condition=(Q(attempt__isnull=True, question_index__isnull=True, reason__in=['TECHNICAL','OTHER']) | Q(attempt__isnull=False, question_index__isnull=False, question_index__lt=30, reason__in=['ANSWER','AMBIGUITY','NOTATION','MULTIPLE','SOURCE','EXPLANATION','OTHER'])), name='site_report_context_valid'),
        models.UniqueConstraint(fields=['reporter','attempt','question_index','reason'], condition=Q(attempt__isnull=False), name='site_report_question_unique'),
        models.CheckConstraint(condition=Q(status__in=['NEW','IN_PROGRESS','RESOLVED','DISMISSED']), name='site_report_status_valid'),
    ]}), migrations.RunPython(protect, migrations.RunPython.noop)]
