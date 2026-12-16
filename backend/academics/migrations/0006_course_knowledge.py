"""Private knowledge store, separate from the existing vector index and original pages."""
from django.db import migrations


def install(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql':
        return
    with schema_editor.connection.cursor() as cur:
        cur.execute('''
        CREATE TABLE equiz_rag.course_knowledge (
            document_id uuid PRIMARY KEY REFERENCES public.document_pedagogique(id) ON DELETE CASCADE,
            fingerprint text NOT NULL,
            analyzer_version text NOT NULL,
            state text NOT NULL CHECK (state IN ('ANALYZING','READY','FAILED')),
            payload jsonb,
            error_code text,
            updated_at timestamptz NOT NULL DEFAULT now(),
            CHECK ((state='READY' AND payload IS NOT NULL AND error_code IS NULL)
                OR (state='FAILED' AND payload IS NULL AND error_code IS NOT NULL)
                OR (state='ANALYZING' AND payload IS NULL AND error_code IS NULL))
        );
        REVOKE ALL ON equiz_rag.course_knowledge FROM PUBLIC;
        ALTER TABLE equiz_rag.course_knowledge ENABLE ROW LEVEL SECURITY;
        DO $rights$
        DECLARE client_role text;
        BEGIN
            FOREACH client_role IN ARRAY ARRAY['anon','authenticated','service_role'] LOOP
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = client_role) THEN
                    EXECUTE format('REVOKE ALL ON equiz_rag.course_knowledge FROM %I', client_role);
                END IF;
            END LOOP;
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'equiz_app') THEN
                GRANT SELECT, INSERT, UPDATE ON equiz_rag.course_knowledge TO equiz_app;
                CREATE POLICY backend_knowledge ON equiz_rag.course_knowledge TO equiz_app USING (true) WITH CHECK (true);
            END IF;
        END; $rights$;
        CREATE FUNCTION equiz_rag.invalidate_knowledge() RETURNS trigger
            LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog AS $body$
        BEGIN
            DELETE FROM equiz_rag.course_knowledge WHERE document_id = NEW.id;
            RETURN NEW;
        END; $body$;
        REVOKE ALL ON FUNCTION equiz_rag.invalidate_knowledge() FROM PUBLIC;
        CREATE TRIGGER invalidate_knowledge AFTER UPDATE OF date_archivage, empreinte, pages
            ON public.document_pedagogique FOR EACH ROW EXECUTE FUNCTION equiz_rag.invalidate_knowledge();
        ''')


def uninstall(apps, schema_editor):
    if schema_editor.connection.vendor == 'postgresql':
        with schema_editor.connection.cursor() as cur:
            cur.execute('''DROP TRIGGER IF EXISTS invalidate_knowledge ON public.document_pedagogique;
                           DROP FUNCTION IF EXISTS equiz_rag.invalidate_knowledge();
                           DROP TABLE IF EXISTS equiz_rag.course_knowledge;''')


class Migration(migrations.Migration):
    dependencies = [('academics', '0005_rag_index')]
    operations = [migrations.RunPython(install, uninstall)]
