-- Run ONLY on the existing E-QUIZ project as the DB administrator, in Supabase SQL Editor.
-- No row is deleted or changed. Only equiz_app receives the narrow permissions.
BEGIN;
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='equiz_app' AND NOT rolbypassrls AND NOT rolsuper)
     OR NOT EXISTS (SELECT 1 FROM pg_class WHERE oid='public.promotion'::regclass AND relrowsecurity) THEN
    RAISE EXCEPTION 'Expected application role or RLS missing';
  END IF;
END $$;
GRANT DELETE ON public.promotion TO equiz_app;
GRANT UPDATE (date_archivage) ON public.promotion TO equiz_app;
-- Physical deletion is possible only for a cohort with no dependencies at all.
DROP POLICY IF EXISTS equiz_final_promotion_delete ON public.promotion;
CREATE POLICY equiz_final_promotion_delete ON public.promotion FOR DELETE TO equiz_app USING (
  NOT EXISTS (SELECT 1 FROM public.module_pedagogique m WHERE m.promotion_id=promotion.id)
  AND NOT EXISTS (SELECT 1 FROM public.affectation_etudiant a WHERE a.promotion_id=promotion.id)
  AND NOT EXISTS (SELECT 1 FROM public.autorisation_enseignant a WHERE a.promotion_id=promotion.id));
DROP POLICY IF EXISTS equiz_final_promotion_delete_guard ON public.promotion;
CREATE POLICY equiz_final_promotion_delete_guard ON public.promotion AS RESTRICTIVE FOR DELETE TO equiz_app USING (
  NOT EXISTS (SELECT 1 FROM public.module_pedagogique m WHERE m.promotion_id=promotion.id)
  AND NOT EXISTS (SELECT 1 FROM public.affectation_etudiant a WHERE a.promotion_id=promotion.id)
  AND NOT EXISTS (SELECT 1 FROM public.autorisation_enseignant a WHERE a.promotion_id=promotion.id));
-- Archived history remains protected by foreign keys. A cohort must have no active dependencies.
DROP POLICY IF EXISTS equiz_final_promotion_archive ON public.promotion;
CREATE POLICY equiz_final_promotion_archive ON public.promotion FOR UPDATE TO equiz_app
USING (date_archivage IS NULL) WITH CHECK (
  date_archivage IS NOT NULL
  AND NOT EXISTS (SELECT 1 FROM public.module_pedagogique m WHERE m.promotion_id=promotion.id AND m.date_archivage IS NULL)
  AND NOT EXISTS (SELECT 1 FROM public.affectation_etudiant a WHERE a.promotion_id=promotion.id AND a.fin IS NULL)
  AND NOT EXISTS (SELECT 1 FROM public.autorisation_enseignant a WHERE a.promotion_id=promotion.id AND a.fin IS NULL));
DROP POLICY IF EXISTS equiz_final_promotion_archive_guard ON public.promotion;
CREATE POLICY equiz_final_promotion_archive_guard ON public.promotion AS RESTRICTIVE FOR UPDATE TO equiz_app
USING (date_archivage IS NULL) WITH CHECK (
  date_archivage IS NOT NULL
  AND NOT EXISTS (SELECT 1 FROM public.module_pedagogique m WHERE m.promotion_id=promotion.id AND m.date_archivage IS NULL)
  AND NOT EXISTS (SELECT 1 FROM public.affectation_etudiant a WHERE a.promotion_id=promotion.id AND a.fin IS NULL)
  AND NOT EXISTS (SELECT 1 FROM public.autorisation_enseignant a WHERE a.promotion_id=promotion.id AND a.fin IS NULL));
SELECT has_table_privilege('equiz_app','public.promotion','DELETE') AS delete_ok,
       has_column_privilege('equiz_app','public.promotion','date_archivage','UPDATE') AS archive_ok;
COMMIT;
