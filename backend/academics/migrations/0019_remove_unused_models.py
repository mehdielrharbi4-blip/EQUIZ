from django.db import migrations


class Migration(migrations.Migration):
    """Drop two unused models from Django state. Tables and rows are left untouched."""

    dependencies = [("academics", "0018_rag_index_chunks_and_jobs")]
    operations = [migrations.SeparateDatabaseAndState(
        database_operations=[],
        state_operations=[migrations.DeleteModel("BankQuestion"), migrations.DeleteModel("BankImport")],
    )]
