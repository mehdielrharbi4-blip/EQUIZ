"""Private, rebuildable passage index. Original text remains in Document.pages."""
from django.db import migrations


def install(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    sql = """
        CREATE EXTENSION IF NOT EXISTS vector;
        CREATE SCHEMA equiz_rag;
        REVOKE ALL ON SCHEMA equiz_rag FROM PUBLIC;
        SET LOCAL search_path = pg_catalog, public, extensions;
        CREATE TABLE equiz_rag.passage (
            document_id uuid NOT NULL REFERENCES public.document_pedagogique(id) ON DELETE CASCADE,
            fingerprint text NOT NULL,
            model_key text NOT NULL,
            page_number integer NOT NULL CHECK (page_number >= 1),
            offset_chars integer NOT NULL CHECK (offset_chars >= 0),
            embedding vector(768) NOT NULL,
            PRIMARY KEY (document_id, fingerprint, model_key, page_number, offset_chars)
        );
        REVOKE ALL ON equiz_rag.passage FROM PUBLIC;
        ALTER TABLE equiz_rag.passage ENABLE ROW LEVEL SECURITY;
        DO $rights$
        DECLARE client_role text;
        BEGIN
            FOREACH client_role IN ARRAY ARRAY['anon','authenticated','service_role'] LOOP
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = client_role) THEN
                    EXECUTE format('REVOKE ALL ON SCHEMA equiz_rag FROM %I', client_role);
                    EXECUTE format('REVOKE ALL ON equiz_rag.passage FROM %I', client_role);
                END IF;
            END LOOP;
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'equiz_app') THEN
                GRANT USAGE ON SCHEMA equiz_rag TO equiz_app;
                GRANT SELECT, INSERT ON equiz_rag.passage TO equiz_app;
                CREATE POLICY backend ON equiz_rag.passage TO equiz_app USING (true) WITH CHECK (true);
            END IF;
        END; $rights$;
        CREATE FUNCTION equiz_rag.invalidate_document() RETURNS trigger
            LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog AS $body$
        BEGIN
            DELETE FROM equiz_rag.passage WHERE document_id = NEW.id;
            RETURN NEW;
        END; $body$;
        REVOKE ALL ON FUNCTION equiz_rag.invalidate_document() FROM PUBLIC;
        CREATE TRIGGER invalidate_rag AFTER UPDATE OF date_archivage, empreinte, pages
            ON public.document_pedagogique FOR EACH ROW EXECUTE FUNCTION equiz_rag.invalidate_document();
    """
    with schema_editor.connection.cursor() as cur:
        cur.execute(sql)
        # Restore the caller's namespace for Django's migration recorder.
        cur.execute("SET LOCAL search_path TO DEFAULT")


class Migration(migrations.Migration):
    dependencies = [("academics", "0004_quiz_attempt")]
    operations = [migrations.RunPython(install)]

