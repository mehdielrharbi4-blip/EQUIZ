"""Automatic one-question turns for READY documents. No browser owns this worker."""
import logging,secrets,threading,time
from django.db import connection,close_old_connections,DatabaseError
from .course_knowledge import JOIN,ACTIVE,VERSION,read_knowledge
from .v42_contract import ORIENTATION,ELIGIBLE,snapshot,ContractError
from .hybrid_scheduler import LIMIT,Rotation,priority
from .hybrid_core import record
from .rag_provider import GenerationError

logger=logging.getLogger(__name__)
_languages=set();_lock=threading.Lock()

def activate(doc_ids,lang):
    if lang!='fr':
        with _lock:_languages.update((str(d),lang) for d in doc_ids)


def discover():
    # Only metadata for READY sources, then actual item kinds. No archived sources.
    with connection.cursor() as cur:
        cur.execute(f'''SELECT d.id,m.types_autorises,k.payload FROM {JOIN}
          JOIN equiz_rag.course_knowledge k ON k.document_id=d.id AND k.fingerprint=d.empreinte
          WHERE {ACTIVE} AND k.state='READY' AND k.analyzer_version=%s''',[VERSION])
        rows=cur.fetchall()
        cur.execute('SELECT DISTINCT document_id,language FROM equiz_rag.hybrid_question')
        languages={(str(d),l) for d,l in cur.fetchall()}
    with _lock:languages.update(_languages)
    import json
    scopes=[]
    for doc,allowed,payload in rows:
        doc=str(doc);allowed=json.loads(allowed) if isinstance(allowed,str) else allowed
        payload=json.loads(payload) if isinstance(payload,str) else payload
        if not isinstance(payload,dict):continue
        eligible={o for i in payload.get('items',[]) if isinstance(i,dict) for o in ELIGIBLE.get(i.get('kind'),())}
        for o in allowed:
            if ORIENTATION.get(o) in eligible:
                for lang in ['fr']+[l for l in ('en','ar') if (doc,l) in languages]:scopes.append((doc,o,lang))
    return scopes


def turn(scope,stop):
    from .models import Document
    from .hybrid_gateway import load,save,producer,history_entry,counts_for
    did,ori,lang=scope
    d=Document.objects.select_related('chapitre__module__promotion').filter(pk=did,extraction='PRET',
      date_archivage__isnull=True,chapitre__date_archivage__isnull=True,
      chapitre__module__date_archivage__isnull=True,chapitre__module__promotion__date_archivage__isnull=True).first()
    if d is None:return 'STALE'
    m=d.chapitre.module
    if ori not in m.types_autorises:return 'STALE'
    try:kb,selected=snapshot([d],read_knowledge([d.pk]),m.pk,m.types_autorises,[ori],VERSION)
    except ContractError:return 'STALE'
    # Match gateway.build's exact snapshot; see source contract.
    rows=load(kb,selected,lang)
    if counts_for(kb,rows).get((did,selected[0]),0)>=LIMIT:return 'FULL'
    if priority.urgent() or stop.is_set():return 'PREEMPTED'
    body=dict(kb=kb,selected=selected,language=lang,seed=secrets.randbelow(2**31),quota={selected[0]:1},
              history=[history_entry(r) for r in rows][:100])
    connection.close();saved=0
    def accept(q):
        nonlocal saved
        try:
            if save(record(q,kb,selected,lang),kb):saved+=1
        finally:connection.close()
    category=producer(body,accept,background=True,stop=stop)
    logger.warning('BANK_TURN orientation=%s language=%s saved=%s stop=%s',ori,lang,saved,category)
    return 'PROGRESS' if saved else category


def run(stop):
    rotation=Rotation();last_scan=0;complete=set()
    while not stop.is_set():
        try:
            now=time.monotonic()
            if now-last_scan>=30 or not rotation.queue:
                scopes=discover();rotation.update(scopes);last_scan=now
                # Revisit full scopes on future scans (PDF replacement/invalidations).
                complete.intersection_update(scopes)
                for k in complete:rotation.delays[k]=now+300
                complete.clear()
            with priority.bank() as admitted:
                if not admitted:k=None
                else:
                    k=rotation.next(time.monotonic())
                    if k is not None:
                        result=turn(k,stop)
                        if result=='FULL':complete.add(k);rotation.delays[k]=time.monotonic()+300
                        elif result=='PREEMPTED':pass
                        else:rotation.outcome(k,result=='PROGRESS',time.monotonic())
            close_old_connections()
            stop.wait(1 if k is not None else 5)
        except (DatabaseError,OSError,GenerationError,ValueError,KeyError,TypeError) as exc:
            logger.warning('BANK_RETRY %s',type(exc).__name__)
            connection.close();stop.wait(30)
        except Exception:
            logger.exception('BANK_UNEXPECTED_ERROR');connection.close();stop.wait(60)
    connection.close()
