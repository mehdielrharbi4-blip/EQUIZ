from django.db import migrations, models
class Migration(migrations.Migration):
    dependencies=[('academics','0011_fast_private_access')]
    operations=[migrations.AddField(model_name='fastscope',name='targets',field=models.JSONField(default=dict))]
