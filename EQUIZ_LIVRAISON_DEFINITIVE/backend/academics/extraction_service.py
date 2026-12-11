"""Pending extraction: PARTIEL + [] is a reserved durable queue marker.
No new schema; only completed, fully extracted text is eligible for Groq.
"""
import hashlib
import json
import logging
import subprocess
import sys
import tempfile
import threading
import queue
from pathlib import Path

logger = logging.getLogger(__name__)
ERRORS = {'INVALID_PDF','PDF_PROTECTED','PDF_PAGE_LIMIT','PDF_TEXT_LIMIT','PDF_UNREADABLE','PDF_PAGE_MISMATCH','PDF_PAGE_TIMEOUT'}

class ExtractionError(ValueError):
    pass


def call_parser(data, *, inspect=False):
    args = [sys.executable, str(Path(__file__).with_name('pdf_extract.py'))]
    if inspect:
        args.append('--inspect')
    # Preflight is bounded. Full extraction is in the background worker.
    if inspect:
        result = subprocess.run(args, input=data, capture_output=True, check=True, timeout=35)
        raw = result.stdout
    else:
        # No total duration cap. A stuck individual page cannot monopolize the worker.
        with tempfile.TemporaryFile() as source, tempfile.TemporaryFile() as output:
            source.write(data); source.seek(0)
            with subprocess.Popen(args, stdin=source, stdout=output, stderr=subprocess.PIPE) as proc:
                events = queue.Queue()
                def read_progress():
                    try:
                        for line in proc.stderr:
                            if line.startswith(b'EQUIZ_PAGE '):
                                events.put(line.decode('ascii', 'replace').strip())
                    finally:
                        events.put(None)
                thread = threading.Thread(target=read_progress, daemon=True)
                thread.start()
                try:
                    while True:
                        try:
                            event = events.get(timeout=180)
                        except queue.Empty:
                            raise ExtractionError('PDF_PAGE_TIMEOUT') from None
                        if event is None:
                            break
                        logger.warning('PDF extraction progress: %s', event.removeprefix('EQUIZ_PAGE '))
                    if proc.wait(timeout=10) != 0:
                        raise ExtractionError('PDF_UNREADABLE')
                finally:
                    if proc.poll() is None:
                        proc.kill()
                    proc.wait()
                    thread.join(timeout=5)
            output.seek(0)
            raw = output.read(12_000_001)
    body = json.loads(raw)
    if not isinstance(body, dict):
        raise ExtractionError('PDF_UNREADABLE')
    if 'error' in body:
        raise ExtractionError(body['error'] if body['error'] in ERRORS else 'PDF_UNREADABLE')
    if inspect:
        if type(body.get('count')) is not int or not 1 <= body['count'] <= 250:
            raise ExtractionError('PDF_UNREADABLE')
    else:
        pages = body.get('pages')
        if (not isinstance(pages,list) or not 1 <= len(pages) <= 250 or not all(isinstance(p,str) for p in pages)
                or sum(map(len,pages)) > 1_000_000 or body.get('state') not in ('PRET','PARTIEL','SCAN')):
            raise ExtractionError('PDF_UNREADABLE')
        for key in ('blank','missing','fallback'):
            indexes=body.get(key)
            if not isinstance(indexes,list) or any(type(i) is not int or not 1<=i<=len(pages) for i in indexes) or len(set(indexes))!=len(indexes):
                raise ExtractionError('PDF_UNREADABLE')
        blank, missing, fallback = (set(body[key]) for key in ('blank','missing','fallback'))
        if blank & missing or (blank|missing) & fallback or {i for i,p in enumerate(pages,1) if not p.strip()} != blank|missing:
            raise ExtractionError('PDF_UNREADABLE')
        expected='PRET' if any(pages) and not missing else 'PARTIEL' if any(pages) else 'SCAN'
        if body['state'] != expected:
            raise ExtractionError('PDF_UNREADABLE')
    return body


# An empty list is a new committed deposit waiting for extraction. The one-empty-
# string marker is reserved for a terminal parser/integrity failure, not a page count.
# Both contain no usable text, so neither can enter the course analyzer.
SCOPE = 'd.date_archivage IS NULL AND c.date_archivage IS NULL AND m.date_archivage IS NULL AND p.date_archivage IS NULL'


def process_pending(document_id=None):
    return _process(document_id, existing=False)


def recover_existing(document_id):
    """Explicit one-time recovery; old extracted pages are kept until a complete result exists."""
    if document_id is None:
        raise ValueError('DOCUMENT_REQUIRED')
    return _process(document_id, existing=True)


def _process(document_id, *, existing):
    from django.db import connection, transaction
    from .course_knowledge import JOIN, require_worker_session
    from . import document_storage as storage
    require_worker_session()
    marker = "d.pages<>'[]'::jsonb" if existing else "d.pages='[]'::jsonb"
    condition = f"{SCOPE} AND d.extraction='PARTIEL' AND {marker} AND NOT EXISTS (SELECT 1 FROM equiz_rag.course_knowledge k WHERE k.document_id=d.id)"
    with connection.cursor() as cur:
        sql = f"SELECT d.id,d.empreinte,d.taille FROM {JOIN} WHERE {condition}"
        params=[]
        if document_id is not None:
            sql += ' AND d.id=%s'; params.append(document_id)
        cur.execute(sql+' ORDER BY d.date_creation,d.id LIMIT 1',params)
        row=cur.fetchone()
    if row is None:
        return None
    doc_id, fingerprint, size = row
    try:
        data=storage.download(doc_id)
    except storage.StorageError:
        logger.warning('Extraction storage unavailable for %s; document preserved',doc_id)
        return ('WAIT', doc_id)
    result=None
    error=None
    if len(data)!=size or hashlib.sha256(data).hexdigest()!=fingerprint:
        error='PDF_INTEGRITY_ERROR'
    else:
        try:
            result=call_parser(data)
        except (ValueError, OSError, subprocess.SubprocessError) as exc:
            error=str(exc) if isinstance(exc,ExtractionError) else 'PDF_UNREADABLE'
    if result is None:
        logger.warning('PDF extraction %s: FAILED | code=%s',doc_id,error)
        if existing:
            return (doc_id,'EXTRACTION_PRESERVED',error)
        result={'pages':[''], 'state':'PARTIEL', 'missing':[], 'blank':[], 'fallback':[]}
    else:
        logger.warning('PDF extraction %s: %s | pages=%d blank=%s missing=%s fallback=%s',doc_id,result['state'],len(result['pages']),result['blank'],result['missing'],result['fallback'])
        if existing and result['state']!='PRET':
            return (doc_id,'EXTRACTION_PRESERVED',result['state'])
    with transaction.atomic(), connection.cursor() as cur:
        require_worker_session()
        cur.execute(f"SELECT d.id FROM {JOIN} WHERE {condition} AND d.id=%s AND d.empreinte=%s FOR UPDATE OF d",[doc_id,fingerprint])
        if cur.fetchone() is None:
            return (doc_id,'SOURCES_CHANGED','EXTRACTION')
        cur.execute("UPDATE public.document_pedagogique SET pages=%s::jsonb, extraction=%s WHERE id=%s",[json.dumps(result['pages'],ensure_ascii=False),result['state'],doc_id])
    return (doc_id,'EXTRACTION_FAILED' if error else 'EXTRACTION_'+result['state'],error or len(result['pages']))
