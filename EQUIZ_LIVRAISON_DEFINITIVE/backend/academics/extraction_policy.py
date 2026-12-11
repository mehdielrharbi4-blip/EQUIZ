"""Shared predicate: a partial PDF is usable only with a real text page."""
TEXT_AVAILABLE = """d.extraction IN ('PRET','PARTIEL') AND EXISTS (
 SELECT 1 FROM jsonb_array_elements_text(CASE WHEN jsonb_typeof(d.pages)='array' THEN d.pages ELSE '[]'::jsonb END) AS pg(page_text)
 WHERE page_text ~ '[^[:space:]]')"""
