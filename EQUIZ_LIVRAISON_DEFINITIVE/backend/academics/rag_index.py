"""Page offsets in PostgreSQL with conditional lazy indexing and cosine retrieval."""
import json
import math
import os
from django.db import DatabaseError, connection, transaction
from .catalog import ORIENTATION_ROWS
from .rag_provider import GenerationError, local_request
from .rag_quiz import Passage

WIDTH = 1152
STRIDE = 960
DEFAULT_MODEL = "embeddinggemma"


def embed(model, texts):
    result = local_request("embed", {"model": model, "input": texts, "truncate": False}, 1048576)
    vectors = result.get("embeddings")
    if not isinstance(vectors, list) or len(vectors) != len(texts):
        raise GenerationError("GENERATOR_INVALID_OUTPUT", 502)
    for v in vectors:
        if (not isinstance(v, list) or len(v) != 768
                or not all(type(x) in (int, float) and -1e12 < x < 1e12 and math.isfinite(x) for x in v)
                or not any(v)):
            raise GenerationError("GENERATOR_INVALID_OUTPUT", 502)
    return [json.dumps(v, separators=(",", ":")) for v in vectors]


def offsets(pages):
    for number, page in enumerate(pages, 1):
        if isinstance(page, str):
            for pos in range(0, len(page), STRIDE):
                part = page[pos:pos + WIDTH].strip()
                if len(part) >= 16:
                    yield number, pos, part


def ensure_index(doc, model, key):
    args = (doc.pk, doc.empreinte, key)
    present = """SELECT 1 FROM equiz_rag.passage
                 WHERE document_id=%s AND fingerprint=%s AND model_key=%s LIMIT 1"""
    with connection.cursor() as cur:
        cur.execute(present, args)
        if cur.fetchone():
            return
    spans = list(offsets(doc.pages))
    rows = []
    for start in range(0, len(spans), 16):
        batch = spans[start:start + 16]
        vectors = embed(model, [text for _, _, text in batch])
        rows.extend((*args, n, pos, v) for (n, pos, _), v in zip(batch, vectors))
    if not rows:
        return
    with transaction.atomic(), connection.cursor() as cur:
        # C archives under a row lock. Discard stale embeddings if C won the race.
        cur.execute("""SELECT id FROM public.document_pedagogique WHERE id=%s AND empreinte=%s
                       AND date_archivage IS NULL FOR SHARE""", args[:2])
        if not cur.fetchone():
            raise GenerationError("SOURCES_CHANGED", 409)
        cur.execute("SET LOCAL search_path = pg_catalog, public, extensions")
        cur.executemany("""INSERT INTO equiz_rag.passage
                        (document_id,fingerprint,model_key,page_number,offset_chars,embedding)
                        VALUES (%s,%s,%s,%s,%s,%s::vector) ON CONFLICT DO NOTHING""", rows)


def vector_index(documents, orientations, rng):
    model = os.getenv("EQUIZ_EMBED_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    # Change the revision when replacing a tag's underlying model or chunking algorithm.
    key = f"{model}|{os.getenv('EQUIZ_EMBED_REVISION', '1')}|{WIDTH}:{STRIDE}"
    labels = [row[2] + " / " + row[3] for row in ORIENTATION_ROWS if row[0] in orientations]
    query_vectors = {}
    selected = []
    if connection.vendor != "postgresql":
        raise GenerationError("INDEX_UNAVAILABLE", 503)
    try:
        for doc in documents:
            chapter = doc.chapitre.titre
            if chapter not in query_vectors:
                topic = f"Chapitre {chapter}. Exercice de {', '.join(labels)}."
                query_vectors[chapter], = embed(model, [topic])
            vector = query_vectors[chapter]
            ensure_index(doc, model, key)
            # Exact nearest neighbours within each authorised PDF. The PK restricts the candidate set.
            with transaction.atomic(), connection.cursor() as cur:
                cur.execute("SET LOCAL search_path = pg_catalog, public, extensions")
                cur.execute("""SELECT page_number, offset_chars, embedding <=> %s::vector AS distance
                               FROM equiz_rag.passage
                               WHERE document_id=%s AND fingerprint=%s AND model_key=%s
                               ORDER BY distance, page_number, offset_chars LIMIT 48""",
                            [vector, doc.pk, doc.empreinte, key])
                for number, pos, distance in cur.fetchall():
                    text = doc.pages[number - 1][pos:pos + WIDTH].strip()
                    selected.append(Passage(str(doc.pk), number, text, round(100 * (1 - distance)), rng.random()))
    except DatabaseError as exc:
        raise GenerationError("INDEX_UNAVAILABLE", 503) from exc
    if not selected:
        raise GenerationError("SOURCES_INSUFFICIENT", 422)
    return selected

