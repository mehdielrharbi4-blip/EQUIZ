"""Separate private reserve; historical attempts are not modified."""
from django.db import migrations

def install(apps,schema_editor):
    if schema_editor.connection.vendor!='postgresql':return
    with schema_editor.connection.cursor() as cur:
        cur.execute("""
        CREATE TABLE equiz_rag.hybrid_question (
          id text PRIMARY KEY CHECK (length(id)=64),
          document_id uuid NOT NULL REFERENCES public.document_pedagogique(id) ON DELETE CASCADE,
          module_id uuid NOT NULL REFERENCES public.module_pedagogique(id) ON DELETE CASCADE,
          fingerprint text NOT NULL, policy text NOT NULL,
          orientation text NOT NULL CHECK (orientation IN ('concepts','calcul','analyse','application','algo','grammaire','vocabulaire','comprehension')),
          language text NOT NULL CHECK (language IN ('fr','en','ar')),
          record jsonb NOT NULL CHECK (jsonb_typeof(record)='object'),
          created_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE INDEX hybrid_question_scope_idx ON equiz_rag.hybrid_question(module_id,document_id,language,orientation,policy);
        ALTER TABLE equiz_rag.hybrid_question ENABLE ROW LEVEL SECURITY;
        REVOKE ALL ON equiz_rag.hybrid_question FROM PUBLIC;
        DO $rights$
        DECLARE r text;
        BEGIN
          FOREACH r IN ARRAY ARRAY['anon','authenticated','service_role'] LOOP
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname=r) THEN
              EXECUTE format('REVOKE ALL ON equiz_rag.hybrid_question FROM %I',r);
            END IF;
          END LOOP;
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='equiz_app') THEN
            GRANT SELECT, INSERT ON equiz_rag.hybrid_question TO equiz_app;
            CREATE POLICY backend_hybrid ON equiz_rag.hybrid_question TO equiz_app USING (true) WITH CHECK (true);
          END IF;
        END; $rights$;
        CREATE FUNCTION equiz_rag.invalidate_hybrid() RETURNS trigger
          LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $body$
        BEGIN
          DELETE FROM equiz_rag.hybrid_question WHERE document_id=NEW.id;
          RETURN NEW;
        END; $body$;
        REVOKE ALL ON FUNCTION equiz_rag.invalidate_hybrid() FROM PUBLIC;
        CREATE TRIGGER invalidate_hybrid AFTER UPDATE OF date_archivage,empreinte,pages,chapitre_id
          ON public.document_pedagogique FOR EACH ROW EXECUTE FUNCTION equiz_rag.invalidate_hybrid();
        """)

def uninstall(apps,schema_editor):
    if schema_editor.connection.vendor!='postgresql':return
    with schema_editor.connection.cursor() as cur:
        cur.execute("""DROP TRIGGER IF EXISTS invalidate_hybrid ON public.document_pedagogique;
        DROP FUNCTION IF EXISTS equiz_rag.invalidate_hybrid();
        DROP TABLE IF EXISTS equiz_rag.hybrid_question;""")

class Migration(migrations.Migration):
    dependencies=[('academics','0007_course_checkpoint')]
    operations=[migrations.RunPython(install,uninstall)]
