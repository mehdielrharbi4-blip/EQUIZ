"""PostgreSQL persistence. One operator worker; no network call inside transactions."""
import json
import logging
from functools import partial
from django.db import connection, transaction
from .course_analyzer import VERSION, analyze_pages, AnalysisError
from .rag_provider import GenerationError
from .course_retry import request_with_retry
from .extraction_policy import TEXT_AVAILABLE

logger = logging.getLogger(__name__)

# Same filter for claim, commit and reads; archived parent data is not reusable.
ACTIVE = f"""d.date_archivage IS NULL AND c.date_archivage IS NULL
 AND m.date_archivage IS NULL AND p.date_archivage IS NULL AND {TEXT_AVAILABLE}"""
JOIN = '''public.document_pedagogique d JOIN public.chapitre c ON c.id=d.chapitre_id
 JOIN public.module_pedagogique m ON m.id=c.module_id
 JOIN public.promotion p ON p.id=m.promotion_id'''
LOCK_ID = 503108411


def ensure_postgres():
    if connection.vendor != 'postgresql':
        raise RuntimeError('COURSE_KNOWLEDGE_REQUIRES_POSTGRESQL')


def acquire_worker():
    ensure_postgres()
    with connection.cursor() as cur:
        cur.execute('SELECT pg_try_advisory_lock(%s)', [LOCK_ID])
        return cur.fetchone()[0]


def release_worker():
    with connection.cursor() as cur:
        cur.execute('SELECT pg_advisory_unlock(%s)', [LOCK_ID])


def require_worker_session():
    """Detect lost/replaced PostgreSQL sessions before any resumable write."""
    with connection.cursor() as cur:
        cur.execute("""SELECT EXISTS(SELECT 1 FROM pg_locks
            WHERE locktype='advisory' AND pid=pg_backend_pid() AND granted
              AND classid=0 AND objid=%s AND objsubid=1 AND mode='ExclusiveLock')""", [LOCK_ID])
        if not cur.fetchone()[0]:
            raise RuntimeError('COURSE_WORKER_SESSION_LOST')


def claim(document_id=None, retry=False, resume=False):
    """Call under the worker lock. READY records are never overwritten for the same version."""
    with transaction.atomic(), connection.cursor() as cur:
        query = f'''SELECT d.id, d.empreinte, d.pages FROM {JOIN}
          LEFT JOIN equiz_rag.course_knowledge k ON k.document_id=d.id
          WHERE {ACTIVE} AND (k.document_id IS NULL OR k.fingerprint<>d.empreinte
            OR k.analyzer_version<>%s'''
        params = [VERSION]
        if retry:
            query += " OR k.state IN ('FAILED','ANALYZING')"
        elif resume:
            query += " OR k.state='ANALYZING'"
        query += ')'
        if document_id is not None:
            query += ' AND d.id=%s'
            params.append(document_id)
        query += ' ORDER BY d.date_creation,d.id LIMIT 1 FOR UPDATE OF d'
        cur.execute(query, params)
        row = cur.fetchone()
        if row is None:
            return None
        doc_id, fingerprint, pages = row
        cur.execute('''INSERT INTO equiz_rag.course_knowledge
            (document_id,fingerprint,analyzer_version,state) VALUES (%s,%s,%s,'ANALYZING')
            ON CONFLICT (document_id) DO UPDATE SET fingerprint=EXCLUDED.fingerprint,
              checkpoint=CASE WHEN course_knowledge.fingerprint=EXCLUDED.fingerprint
                AND course_knowledge.analyzer_version=EXCLUDED.analyzer_version
                AND course_knowledge.state<>'READY' THEN course_knowledge.checkpoint ELSE NULL END,
              analyzer_version=EXCLUDED.analyzer_version,state='ANALYZING',payload=NULL,error_code=NULL,updated_at=now()''',
            [doc_id, fingerprint, VERSION])
        return doc_id, fingerprint, json.loads(pages) if isinstance(pages, str) else pages


class SourcesChanged(RuntimeError):
    pass


def require_active_job(doc_id, fingerprint):
    require_worker_session()
    with connection.cursor() as cur:
        cur.execute(f"""SELECT 1 FROM {JOIN} JOIN equiz_rag.course_knowledge k
            ON k.document_id=d.id AND k.fingerprint=d.empreinte
            WHERE d.id=%s AND d.empreinte=%s AND {ACTIVE}
              AND k.analyzer_version=%s AND k.state='ANALYZING'""",
                    [doc_id, fingerprint, VERSION])
        if cur.fetchone() is None:
            raise SourcesChanged()


def load_checkpoint(doc_id, fingerprint):
    require_worker_session()
    with connection.cursor() as cur:
        cur.execute("""SELECT checkpoint FROM equiz_rag.course_knowledge
            WHERE document_id=%s AND fingerprint=%s AND analyzer_version=%s AND state='ANALYZING'""",
                    [doc_id, fingerprint, VERSION])
        row = cur.fetchone()
    if row is None:
        raise SourcesChanged()
    raw = row[0]
    return [] if raw is None else json.loads(raw) if isinstance(raw, str) else raw


def save_checkpoint(doc_id, fingerprint, block, total):
    with transaction.atomic(), connection.cursor() as cur:
        require_worker_session()
        cur.execute(f"""SELECT d.id FROM {JOIN} WHERE d.id=%s AND d.empreinte=%s
                       AND {ACTIVE} FOR UPDATE OF d""", [doc_id, fingerprint])
        if cur.fetchone() is None:
            raise SourcesChanged()
        cur.execute("""UPDATE equiz_rag.course_knowledge SET
            checkpoint=COALESCE(checkpoint, '[]'::jsonb) || jsonb_build_array(%s::jsonb),
            updated_at=now()
            WHERE document_id=%s AND fingerprint=%s AND analyzer_version=%s AND state='ANALYZING'
              AND COALESCE(jsonb_array_length(checkpoint), 0)=%s""",
                    [json.dumps(block, ensure_ascii=False), doc_id, fingerprint, VERSION, block['index']])
        if cur.rowcount != 1:
            raise SourcesChanged()
    logger.warning('Course analysis progress: %d/%d passages saved (page %d)',
                   block['index'] + 1, total, block['page'])


def finish(doc_id, fingerprint, payload=None, error=None):
    with transaction.atomic(), connection.cursor() as cur:
        cur.execute(f'''SELECT d.id FROM {JOIN} WHERE d.id=%s AND d.empreinte=%s AND {ACTIVE} FOR UPDATE OF d''',
                    [doc_id, fingerprint])
        if cur.fetchone() is None:
            return False
        cur.execute('''UPDATE equiz_rag.course_knowledge SET state=%s,payload=%s::jsonb,error_code=%s,checkpoint=CASE WHEN %s THEN checkpoint ELSE NULL END,updated_at=now()
            WHERE document_id=%s AND fingerprint=%s AND analyzer_version=%s AND state='ANALYZING' ''',
            ['FAILED' if error else 'READY', json.dumps(payload, ensure_ascii=False) if payload is not None else None,
             error, bool(error), doc_id, fingerprint, VERSION])
        return cur.rowcount == 1


def process_one(document_id=None, retry=False, analyzer=analyze_pages):
    require_worker_session()
    job = claim(document_id, retry, resume=True)
    if job is None:
        return None
    doc_id, fingerprint, pages = job
    try:
        if analyzer is analyze_pages:
            completed = load_checkpoint(doc_id, fingerprint)
            logger.warning('Course analysis resume: %d saved passages', len(completed))
            payload = analyzer(pages, completed=completed,
                on_checkpoint=lambda block, total: save_checkpoint(doc_id, fingerprint, block, total),
                request=partial(request_with_retry, check_session=lambda: require_active_job(doc_id, fingerprint)))
        else:
            payload = analyzer(pages)
    except SourcesChanged:
        return doc_id, 'SOURCES_CHANGED', 'DOCUMENT_CHANGED'
    except (AnalysisError, GenerationError) as exc:
        code = exc.code if isinstance(exc, GenerationError) else str(exc)
        require_worker_session()
        ok = finish(doc_id, fingerprint, error=code)
        return doc_id, 'FAILED' if ok else 'SOURCES_CHANGED', code
    require_worker_session()
    ok = finish(doc_id, fingerprint, payload=payload)
    return doc_id, 'READY' if ok else 'SOURCES_CHANGED', len(payload['items'])


def read_knowledge(document_ids):
    """Internal only: caller MUST first check student access to every requested document."""
    ensure_postgres()
    if not document_ids:
        return {}
    with connection.cursor() as cur:
        cur.execute(f'''SELECT d.id,k.payload FROM {JOIN} JOIN equiz_rag.course_knowledge k
          ON k.document_id=d.id AND k.fingerprint=d.empreinte WHERE {ACTIVE}
          AND k.analyzer_version=%s AND k.state='READY' AND d.id=ANY(%s::uuid[])''',
          [VERSION, [str(v) for v in document_ids]])
        return {str(doc_id): json.loads(payload) if isinstance(payload, str) else payload for doc_id, payload in cur.fetchall()}
