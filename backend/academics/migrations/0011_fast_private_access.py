from django.db import migrations

def secure(apps, schema_editor):
    if schema_editor.connection.vendor!='postgresql':return
    for table in ('academics_fastquestion','academics_fastscope','academics_fastprovidercooldown'):
        schema_editor.execute(f'ALTER TABLE {table} ENABLE ROW LEVEL SECURITY')
        schema_editor.execute(f'REVOKE ALL ON {table} FROM PUBLIC')
        schema_editor.execute("""DO $guard$ DECLARE r text; BEGIN
          FOREACH r IN ARRAY ARRAY['anon','authenticated','service_role'] LOOP
            IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname=r) THEN
              EXECUTE format('REVOKE ALL ON %I FROM %I', '__TABLE__', r);
            END IF;
          END LOOP;
          IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='equiz_app') THEN
            EXECUTE format('GRANT SELECT,INSERT,UPDATE,DELETE ON %I TO equiz_app','__TABLE__');
            EXECUTE format('CREATE POLICY fast_backend_only ON %I TO equiz_app USING (true) WITH CHECK (true)','__TABLE__');
          END IF;
        END $guard$""".replace('__TABLE__',table).replace('%I','%%I'))

class Migration(migrations.Migration):
    dependencies=[('academics','0010_fastscope_fastquestion')]
    operations=[migrations.RunPython(secure,migrations.RunPython.noop)]
