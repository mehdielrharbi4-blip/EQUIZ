"""DB-backed hybrid generation. Private records; no long DB transaction during AI."""
import json, logging, os, queue, re, secrets, subprocess, sys, tempfile, threading, time
from pathlib import Path
from django.db import connection, transaction, DatabaseError
from .course_knowledge import JOIN, ACTIVE, VERSION
from .hybrid_core import POLICY, record, compose, finalize, shuffle_answers, open_sources
from .hybrid_scheduler import LIMIT, priority, bank_config
from .v42_contract import canonical, REVERSE
from .v42_contract import convert_rows
from .rag_provider import GenerationError

logger=logging.getLogger(__name__)

def enabled():
    return os.getenv('EQUIZ_LOGIC_MODE')=='api' and os.getenv('EQUIZ_LOGIC_HYBRID')=='1'

def configured():
    if connection.vendor!='postgresql':return False
    with connection.cursor() as cur:
        cur.execute("SELECT to_regclass('equiz_rag.hybrid_question') IS NOT NULL")
        return bool(cur.fetchone()[0])

def load(kb,selected,lang):
    with connection.cursor() as cur:
        cur.execute("""SELECT record FROM equiz_rag.hybrid_question
            WHERE module_id=%s AND document_id=ANY(%s::uuid[]) AND orientation=ANY(%s::text[])
              AND language=%s AND policy=%s ORDER BY created_at DESC,id""",
            [kb['module_id'],[d['doc_id'] for d in kb['documents']],selected,lang,POLICY])
        return [json.loads(r) if isinstance(r,str) else r for r, in cur.fetchall()]

def save(r,kb):
    # Lock document against a simultaneous archive/change; do not hold lock across inference.
    ref=r['question']['references'][0]
    doc=next(d for d in kb['documents'] if d['doc_id']==r['document_id'])
    page=doc['page_contexts'][str(ref['page'])]
    item=next(i for i in doc['items'] if i['item_id']==ref['item_id'])
    anchor=json.dumps([dict(id=item['item_id'],page=item['page'],evidence=item['texte_source'],title=item['notion'])],ensure_ascii=False)
    with transaction.atomic(),connection.cursor() as cur:
        cur.execute(f"""SELECT d.id FROM {JOIN} JOIN equiz_rag.course_knowledge k ON k.document_id=d.id
            WHERE {ACTIVE} AND d.id=%s AND d.empreinte=%s AND m.id=%s
              AND d.pages->>%s=%s AND k.fingerprint=d.empreinte
              AND k.state='READY' AND k.analyzer_version=%s
              AND m.types_autorises ? %s AND k.payload->'items' @> %s::jsonb
            FOR SHARE OF d""",[r['document_id'],r['fingerprint'],r['module_id'],ref['page']-1,page,VERSION,REVERSE[r['orientation']],anchor])
        if cur.fetchone() is None:return False
        # Serialize inserts for this partition across processes. No extra DDL rights.
        cur.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",['equiz-hybrid-cap:'+r['document_id']+':'+r['orientation']+':'+r['language']])
        cur.execute("""SELECT record FROM equiz_rag.hybrid_question WHERE document_id=%s AND fingerprint=%s
                      AND orientation=%s AND language=%s AND policy=%s""",
                    [r['document_id'],r['fingerprint'],r['orientation'],r['language'],POLICY])
        existing=[json.loads(x) if isinstance(x,str) else x for x, in cur.fetchall()]
        def stem(q):return canonical((q['contexte'].strip()+'\n\n' if q['contexte'].strip() else '')+q['question'].strip())
        if len(existing)>=LIMIT or any(stem(x['question'])==stem(r['question']) for x in existing):return False
        cur.execute("""INSERT INTO equiz_rag.hybrid_question
          (id,document_id,module_id,fingerprint,policy,orientation,language,record)
          VALUES (%s,%s,%s,%s,%s,%s,%s,%s::jsonb) ON CONFLICT (id) DO NOTHING""",
          [r['id'],r['document_id'],r['module_id'],r['fingerprint'],POLICY,r['orientation'],r['language'],json.dumps(r,ensure_ascii=False)])
        return cur.rowcount==1

def producer(body,on_question,*,background=False,stop=None):
    root=Path(__file__).resolve().parents[1]/'equiz_logic_api'
    allowed={'PATH','SYSTEMROOT','WINDIR','TEMP','TMP','USERPROFILE','HOME','APPDATA','LOCALAPPDATA',
      'HTTP_PROXY','HTTPS_PROXY','NO_PROXY','ALL_PROXY','SSL_CERT_FILE','SSL_CERT_DIR',
      'EQUIZ_GROQ_API_KEY','EQUIZ_LOGIC_API_ALLOW_COURSE','EQUIZ_ADAPTIVE_APPROVALS',
      'EQUIZ_GOOGLE_API_KEY','EQUIZ_OPENROUTER_API_KEY','EQUIZ_CF_API_TOKEN','EQUIZ_CF_ACCOUNT_ID',
      'EQUIZ_NVIDIA_API_KEY','EQUIZ_FREE_ONLY_GROQ','EQUIZ_FREE_ONLY_GOOGLE','EQUIZ_FREE_ONLY_ROUTER',
      'EQUIZ_FREE_ONLY_CLOUDFLARE','EQUIZ_FREE_ONLY_NVIDIA'}
    env={k:v for k,v in os.environ.items() if k.upper() in allowed}
    env.update(PYTHONIOENCODING='utf-8',PYTHONUTF8='1')
    if background:
        cfg=bank_config(json.loads(env.get('EQUIZ_ADAPTIVE_APPROVALS','{}')))
        if not cfg['author'] or not cfg['judge']:return 'UNAVAILABLE'
        env['EQUIZ_ADAPTIVE_APPROVALS']=json.dumps(cfg)
    raw=json.dumps(body,ensure_ascii=False).encode('utf8')
    if len(raw)>12*1024*1024:raise GenerationError('SOURCES_INSUFFICIENT',422)
    events=queue.Queue();category='UNAVAILABLE'
    with tempfile.TemporaryFile() as source,tempfile.TemporaryFile() as errors:
        source.write(raw);source.seek(0)
        with subprocess.Popen([sys.executable,'-u',str(root/'hybrid_cli.py')],cwd=root,env=env,
                              stdin=source,stdout=subprocess.PIPE,stderr=errors) as proc:
            def reader():
                try:
                    while True:
                        line=proc.stdout.readline(128*1024)
                        if not line:break
                        events.put(line)
                finally:events.put(None)
            thread=threading.Thread(target=reader,daemon=True);thread.start()
            deadline=time.monotonic()+130
            try:
                preempt_at=None
                while time.monotonic()<deadline:
                    if background and (priority.urgent() or (stop and stop.is_set())):
                        if preempt_at is None:preempt_at=time.monotonic()+5
                        if time.monotonic()>=preempt_at:
                            category='PREEMPTED';break
                    try:line=events.get(timeout=min(.25,max(.01,deadline-time.monotonic())))
                    except queue.Empty:continue
                    if line is None:break
                    if len(line)>=128*1024:raise GenerationError('GENERATOR_INVALID_OUTPUT',422)
                    try:obj=json.loads(line)
                    except ValueError:raise GenerationError('GENERATOR_INVALID_OUTPUT',422)
                    if not isinstance(obj,dict):raise GenerationError('GENERATOR_INVALID_OUTPUT',422)
                    if set(obj)=={'question'}:
                        on_question(obj['question'])
                    elif set(obj)=={'done','metrics'}:
                        category=obj['done'] if obj['done'] in ('COMPLETE','RATE_LIMITED','UNAVAILABLE','VALIDATION','LOCAL_ERROR') else 'LOCAL_ERROR'
                        metrics=obj['metrics']
                        if isinstance(metrics,dict) and set(metrics)=={'accepted','events','tokens'} and type(metrics['accepted']) is int and all(isinstance(metrics[k],dict) and all(isinstance(a,str) and re.fullmatch(r'[a-zA-Z0-9_:\-]{1,100}',a) and type(v) is int for a,v in metrics[k].items()) for k in ('events','tokens')):
                            logger.warning('HYBRID_METRICS %s',json.dumps(metrics))
                    else:raise GenerationError('GENERATOR_INVALID_OUTPUT',422)
            finally:
                if proc.poll() is None:proc.kill()
                proc.wait();thread.join(3)
    return category

def counts_for(kb,records):
    from collections import Counter
    fingerprints={d['doc_id']:d['fingerprint'] for d in kb['documents']}
    return Counter((r['document_id'],r['orientation']) for r in records
                   if isinstance(r,dict) and r.get('document_id') in fingerprints
                   and r.get('fingerprint')==fingerprints[r['document_id']])


def history_entry(r):
    q=r['question']
    return {k:q[k] for k in ('question','contexte','source_key','orientation')}


def generate(kb,selected,config,previous,*,produce=producer):
    if connection.in_atomic_block or not connection.get_autocommit():raise GenerationError('GENERATOR_UNAVAILABLE',503)
    if not configured():raise GenerationError('GENERATOR_UNCONFIGURED',503)
    lang=config.get('language','fr');seed=secrets.randbelow(2**31)
    from .hybrid_bank import activate
    activate([d['doc_id'] for d in kb['documents']],lang)
    def finish(chosen):return shuffle_answers(finalize(chosen,kb,selected,lang,[]),seed)
    def selection(records,quota=None,reuse=False):return compose(records,kb,selected,lang,previous,seed,quota,reuse=reuse)
    try:
        records=load(kb,selected,lang)
        chosen,missing,quota=selection(records)
        logger.warning('HYBRID_RESERVE hit=%d missing=%d',len(chosen),sum(missing.values()))
        if not any(missing.values()):return finish(chosen)
        with priority.student():
            # The worker may have saved another question while the student waited.
            records=load(kb,selected,lang);chosen,missing,quota=selection(records)
            if not any(missing.values()):return finish(chosen)
            pending=[o for o in selected if missing[o]]
            filtered,available=open_sources(kb,pending,counts_for(kb,records),LIMIT)
            category='FULL';saved=0
            if available:
                # Prevent duplication with existing bank, not just the student's history.
                # Up to 100 entries supported by the established engine contract.
                hist=[history_entry(r) for r in records if r.get('orientation') in available][:100]
                body=dict(kb=filtered,selected=available,language=lang,seed=seed,
                          quota={o:missing[o] for o in available},history=hist)
                connection.close()
                def accept(q):
                    nonlocal saved
                    r=record(q,kb,selected,lang)
                    try:
                        if save(r,kb):saved+=1
                    finally:connection.close()
                category=produce(body,accept)
            records=load(kb,selected,lang)
            chosen,missing,_=selection(records,quota)
            logger.warning('HYBRID_RESULT saved=%d available=%d missing=%d stop=%s',saved,len(chosen),sum(missing.values()),category)
            if not any(missing.values()):return finish(chosen)
            # Prefer novel items; once exhausted or providers unavailable, repeat the
            # oldest compatible ones. Never duplicate inside one quiz.
            chosen,missing,_=selection(records,quota,reuse=True)
            if any(missing.values()):
                # The previous balanced quota may no longer be optimal after production.
                chosen,missing,_=selection(records,reuse=True)
            if not any(missing.values()):return finish(chosen)
            raise GenerationError('GENERATOR_RESERVE_BUILDING',503,retry_after=30)
    except (DatabaseError,OSError) as e:
        raise GenerationError('GENERATOR_UNAVAILABLE',503) from e
    except (ValueError,KeyError,TypeError,StopIteration,AttributeError) as e:
        raise GenerationError('GENERATOR_INVALID_OUTPUT',422) from e
