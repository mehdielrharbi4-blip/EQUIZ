from django.db import migrations, models
from django.db.models import Q
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies = [('academics', '0013_fast_assignments')]
    operations = [
        migrations.AddField(model_name='sitereport', name='module', field=models.ForeignKey(to='academics.module', on_delete=django.db.models.deletion.PROTECT, null=True, blank=True, db_index=False)),
        migrations.AlterField(model_name='sitereport', name='reason', field=models.CharField(max_length=24, choices=[(v,v) for v in ('ANSWER','AMBIGUITY','NOTATION','MULTIPLE','SOURCE','EXPLANATION','TECHNICAL','OTHER','PEDAGOGICAL')])),
        migrations.RemoveConstraint(model_name='sitereport', name='site_report_context_valid'),
        migrations.AddConstraint(model_name='sitereport', constraint=models.CheckConstraint(condition=(Q(module__isnull=True, attempt__isnull=True, question_index__isnull=True, reason__in=['TECHNICAL','OTHER']) | Q(module__isnull=True, attempt__isnull=False, question_index__isnull=False, question_index__lt=30, reason__in=['ANSWER','AMBIGUITY','NOTATION','MULTIPLE','SOURCE','EXPLANATION','OTHER']) | Q(module__isnull=False, attempt__isnull=True, question_index__isnull=True, reason='PEDAGOGICAL')), name='site_report_context_valid')),
        migrations.AddIndex(model_name='sitereport', index=models.Index(fields=['module'], name='site_report_module_idx')),
    ]
