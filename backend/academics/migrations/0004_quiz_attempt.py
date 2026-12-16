import uuid
import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models
from django.db.models import Q

class Migration(migrations.Migration):
    dependencies = [('academics','0003_document'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [migrations.CreateModel(name='QuizAttempt', fields=[
        ('id',models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, serialize=False)),
        ('session_id',models.CharField(max_length=64)),('lease_hash',models.CharField(max_length=64)),
        ('state',models.CharField(max_length=10, choices=[('ACTIVE','Active'),('SUBMITTED','Submitted'),('CANCELLED','Cancelled')],default='ACTIVE')),
        ('configuration',models.JSONField()),('questions',models.JSONField()),('answers',models.JSONField(default=list)),
        ('correct_count',models.PositiveSmallIntegerField(null=True)),('created_at',models.DateTimeField(default=django.utils.timezone.now)),
        ('expires_at',models.DateTimeField()),('ended_at',models.DateTimeField(null=True)),
        ('student',models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to=settings.AUTH_USER_MODEL)),
        ('module',models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to='academics.module')),
    ],options={'db_table':'quiz_attempt','indexes':[models.Index(fields=['student','-created_at'],name='quiz_student_history_idx')], 'constraints':[models.CheckConstraint(condition=(Q(state='ACTIVE', ended_at__isnull=True, correct_count__isnull=True) | Q(state='CANCELLED', ended_at__isnull=False, correct_count__isnull=True) | Q(state='SUBMITTED', ended_at__isnull=False, correct_count__isnull=False, correct_count__lte=30)), name='quiz_attempt_state_valid')]})]
