"""Bounded Groq transport for the existing E-QUIZ batch controller.
Only selected evidence is transmitted. No database or course persistence here.
"""
import json, math, re, time
import httpx
from adaptive import MODELS, error_for, RemoteError, allowed_provider
from api_transport import APIError, GROQ_URL
from gpu import parse_output
from simple import Invalid
from engine import SYSTEM
import os

# Conservative engineering budgets, not asserted provider limits.
MAX_ESTIMATE = 6200
MAX_BYTES = 11000
OUTPUT_PER_SLOT = {'questions': 420, 'solutions': 580, 'reviews': 430}

class Oversize(Exception):
    pass


def compact_json(x):
    return json.dumps(x, ensure_ascii=False, separators=(',', ':'))


def make_body(model, stage, instruction, payload, fields, role):
    # Use a compact field template rather than a repeated JSON schema per slot.
    names = list(fields)
    prompt = instruction + '\nKeys: ' + compact_json(names) + '\nDATA JSON:\n' + compact_json(payload)
    limit = OUTPUT_PER_SLOT[stage] * len(payload) + (500 if role=='judge' else 300)
    body = {'model':model.model,'messages':[{'role':'system','content':SYSTEM}, {'role':'user','content':prompt}],
            'temperature':0.15 if role=='author' else 0.05,'max_completion_tokens':limit,
            'response_format':{'type':'json_object'}}
    body['reasoning_effort']='low' if model.identity.startswith('oss') else 'none'
    return body


def request_size(body):
    # UTF-8 / 2 is a deliberately conservative estimate; the provider remains authoritative.
    n=len(compact_json(body).encode('utf8'))
    return n, math.ceil(n/2)+body['max_completion_tokens']


def config():
    scope={'orientations':['concepts','calcul','analyse','application','algo','grammaire','vocabulaire','comprehension'], 'languages':['fr','en','ar']}
    return {'author':{'qwen':scope,'oss20':scope}, 'judge':{'oss120':scope,'oss20':scope}}


def reset_seconds(raw):
    m=re.fullmatch(r'(?:(\d+)h)?(?:(\d+)m)?(?:(\d+(?:\.\d+)?)s)?',raw or '')
    if not m or not any(m.groups()):return None
    h,mi,s=(float(x or 0) for x in m.groups());return h*3600+mi*60+s


def send(pool, model, role, stage, body):
    size, estimate=request_size(body)
    if size>MAX_BYTES or estimate>MAX_ESTIMATE:raise Oversize()
    if model.provider not in ('groq','freellmapi') or not allowed_provider(model):raise APIError(403,'API_FREE_ONLY_REQUIRED')
    left=pool.deadline-time.monotonic()
    if left<=0:raise APIError(503,'API_DEADLINE')
    with pool.journal.lock:
        pool.journal.events['transport:requests']+=1
        pool.journal.events['transport:bytes']+=size
        pool.journal.events['transport:max_bytes']=max(pool.journal.events['transport:max_bytes'],size)
        pool.journal.events['transport:max_estimate']=max(pool.journal.events['transport:max_estimate'],estimate)
    if model.provider=='freellmapi':
        from freellm_transport import send_request
        r=send_request(pool,model,body)
    else:
        try:
            r=pool.client.post(GROQ_URL,headers={'Authorization':'Bearer '+os.environ[model.keyvar], 'Content-Type':'application/json'},content=compact_json(body).encode('utf8'),timeout=min(35,left))
        except httpx.HTTPError as exc:
            pool.journal.event(model.alias,'NETWORK_'+type(exc).__name__)
            raise RemoteError(503,'API_NETWORK',model.alias,20) from exc
    if r.status_code==413:
        pool.journal.event(model.alias,'API_HTTP_413')
        raise Oversize()
    if r.status_code!=200:
        err=error_for(r,model)
        # Some minute limits omit Retry-After. Respect the provider's token reset.
        if r.status_code==429 and err.reason=='QUOTA_UNKNOWN' and not r.headers.get('retry-after'):
            reset=reset_seconds(r.headers.get('x-ratelimit-reset-tokens'))
            if reset is not None and 0<reset<=65:
                err=RemoteError(429,err.reason,err.scope,max(1,reset))
        raise err
    try:
        d=r.json(); c=d['choices'][0];raw=c['message']['content']
        usage=d.get('usage',{}); tokens=usage.get('total_tokens',0)
        pool.journal.event(model.alias,'ok',tokens if model.provider=='groq' and type(tokens) is int else 0)
        # Do not burn a request if the authoritative header reports zero remaining.
        for header,reset_header,why in (
                ('x-ratelimit-remaining-requests','x-ratelimit-reset-requests','QUOTA_DAILY_REQUESTS'),
                ('x-ratelimit-remaining-tokens','x-ratelimit-reset-tokens','QUOTA_UNKNOWN')):
            if model.provider=='groq' and r.headers.get(header)=='0':
                delay=reset_seconds(r.headers.get(reset_header))
                if delay is not None and 0<delay<=86400:
                    pool.defer(RemoteError(429,why,model.alias,max(1,delay)))
                    pool.journal.event(model.alias,'QUOTA_PACING')
        if c.get('finish_reason')!='stop' or not isinstance(raw,str):raise Invalid('truncated response')
        # Existing parser repairs identifiable TeX JSON escapes only.
        from gpu import repair_math_json
        raw=raw.strip()
        if raw.startswith('```') and raw.endswith('```'):raw=re.sub(r'^```(?:json)?\s*|\s*```$','',raw,flags=re.I)
        value=json.loads(repair_math_json(raw))
        if not isinstance(value,dict):raise Invalid('expected object')
        return value
    except (ValueError,TypeError,KeyError,IndexError,AttributeError) as exc:
        raise Invalid('invalid structured response') from exc


def ask(pool, role, lang, candidates, specs, stage, instruction):
    """Split only the failed stage; keep other slots and prior validated questions.
    Return one entry per requested candidate, None for a rejected/unusable slot.
    """
    if not candidates:return []
    if getattr(pool,'compact_stop',None):return [None]*len(candidates)
    def split(reason):
        pool.journal.event('transport',reason)
        if len(candidates)==1:
            pool.journal.event('transport','unusable_single')
            return [None]
        k=len(candidates)//2
        first=ask(pool,role,lang,candidates[:k],specs[:k],stage,instruction)
        try: second=ask(pool,role,lang,candidates[k:],specs[k:],stage,instruction)
        except APIError as exc:
            # Preserve successful siblings (especially independent audit results).
            pool.compact_stop=exc
            second=[None]*(len(candidates)-k)
        return first+second
    payload={};fields=[]
    for c,(_,item,fs) in zip(candidates,specs):
        sid='q'+str(c['id']);payload[sid]=item
        fields.extend(sid+'_'+k for k in fs)
    # preflight before reserving an API call
    sample=make_body(MODELS['qwen'],stage,instruction,payload,fields,role)
    n,est=request_size(sample)
    if n>MAX_BYTES or est>MAX_ESTIMATE:return split('local_split')
    old=pool.config
    orientations={c['orientation'] for c in candidates}
    pool.config={r:{a:s for a,s in rows.items() if a in MODELS and MODELS[a].provider==getattr(pool,'transport_provider','groq') and orientations<=set(s['orientations']) and lang in s['languages']} for r,rows in old.items()}
    other='judge' if role=='author' else 'author'
    excluded=set().union(*(c.get('_models_'+other,set()) for c in candidates))
    own=set().union(*(c.get('_models_'+role,set()) for c in candidates))
    attempted=set(); last=None; retried=False; invalid=False; reason=None
    try:
        while True:
            try:m=pool.reserve(role,candidates[0]['orientation'],lang,excluded,attempted,own)
            except APIError as e:
                if invalid:return [None]*len(candidates)
                if len(candidates)>1 and e.reason=='API_NO_INDEPENDENT_MODEL':reason='identity_split';break
                raise last or e
            attempted.add(m.alias)
            for c in candidates:c.setdefault('_models_'+role,set()).add(m.identity)
            own.add(m.identity)
            try:
                value=send(pool,m,role,stage,make_body(m,stage,instruction,payload,fields,role))
                out=[]
                for c,(_,_,fs) in zip(candidates,specs):
                    sid='q'+str(c['id'])+'_'
                    try:
                        if {k[len(sid):] for k in value if k.startswith(sid)}!=set(fs):raise Invalid('slot fields')
                        part={k:value[sid+k] for k in fs}
                        out.append(parse_output(compact_json(part),fs))
                        c.setdefault('_used_'+role,set()).add(m.alias)
                    except (ValueError,KeyError,TypeError):
                        out.append(None);pool.journal.event(m.alias,'INVALID_SLOT')
                return out
            except Oversize:
                reason='remote_split';break
            except RemoteError as e:
                last=e;pool.defer(e);pool.journal.event(m.alias,e.reason)
                if m.provider=='groq' and e.status==429 and e.delay<=65 and not retried:
                    attempted.discard(m.alias);retried=True
            except Invalid:
                invalid=True;pool.journal.event(m.alias,'INVALID_JSON')
                # Split a malformed multi-slot response rather than repeat it on every model.
                if len(candidates)>1:reason='json_split';break
            finally:pool.release(m)
    finally:pool.config=old
    return split(reason or 'split')
