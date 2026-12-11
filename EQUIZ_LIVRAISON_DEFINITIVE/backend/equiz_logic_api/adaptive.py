"""Local multi-provider prototype. No course data persisted; no dynamic model routing."""
import json, os, re, threading, time, math
from dataclasses import dataclass
from pathlib import Path
from collections import Counter
from email.utils import parsedate_to_datetime
import httpx
from simple import Invalid
from engine import SYSTEM
from gpu import schema, parse_output, token_limit
from api_transport import APIError, SafeJournal, AUTHOR_MODEL, JUDGE_MODEL, GROQ_URL, ROUTER_URL

@dataclass(frozen=True)
class Model:
    alias: str
    provider: str
    model: str
    identity: str
    keyvar: str

MODELS = {m.alias:m for m in (
    Model('qwen','groq',AUTHOR_MODEL,'qwen38-27b','EQUIZ_GROQ_API_KEY'),
    Model('oss120','groq',JUDGE_MODEL,'oss120','EQUIZ_GROQ_API_KEY'),
    Model('oss20','groq','openai/gpt-oss-20b','oss20','EQUIZ_GROQ_API_KEY'),
    Model('gemini','google','gemini-3.8-flash','gemini38-flash','EQUIZ_GOOGLE_API_KEY'),
    Model('gemma26','google','gemma-4-26b-a4b-it','gemma4-26b','EQUIZ_GOOGLE_API_KEY'),
    Model('gemma31','google','gemma-4-31b-it','gemma4-31b','EQUIZ_GOOGLE_API_KEY'),
    Model('nemotron','router','nvidia/nemotron-3-ultra-550b-a55b:free','nemotron3-ultra','EQUIZ_OPENROUTER_API_KEY'),
    Model('cf-gemma26','cloudflare','@cf/google/gemma-4-26b-a4b-it','gemma4-26b','EQUIZ_CF_API_TOKEN'),
    Model('cf-glm','cloudflare','@cf/zai-org/glm-4.7-flash','glm47-flash','EQUIZ_CF_API_TOKEN'),
    Model('cf-nemotron','cloudflare','@cf/nvidia/nemotron-3-120b-a12b','nemotron3-120b','EQUIZ_CF_API_TOKEN'),
    Model('nim-qwen','nvidia','qwen/qwen3.5-122b-a10b','qwen35-122b','EQUIZ_NVIDIA_API_KEY'),
    Model('router-nano','router','nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free','nemotron3-nano-omni','EQUIZ_OPENROUTER_API_KEY'),
    Model('router-lightning','router','nvidia/nemotron-3.5-lightning:free','nemotron35-lightning','EQUIZ_OPENROUTER_API_KEY'),
    Model('router-gemma26','router','google/gemma-4-26b-a4b-it:free','gemma4-26b','EQUIZ_OPENROUTER_API_KEY'),
    Model('router-gemma31','router','google/gemma-4-31b-it:free','gemma4-31b','EQUIZ_OPENROUTER_API_KEY'),
    # Candidates only: explicit approval and free-account flags remain mandatory.
    Model('router-deepseek-r1','router','deepseek/deepseek-r1:free','deepseek-r1','EQUIZ_OPENROUTER_API_KEY'),
    Model('router-deepseek-v3','router','deepseek/deepseek-chat:free','deepseek-v3','EQUIZ_OPENROUTER_API_KEY'),
    Model('nim-deepseek-pro','nvidia','deepseek-ai/deepseek-v4-pro','deepseek-v4-pro','EQUIZ_NVIDIA_API_KEY'),
    Model('nim-deepseek-flash','nvidia','deepseek-ai/deepseek-v4.1-flash','deepseek-v4.1-flash','EQUIZ_NVIDIA_API_KEY'),
    Model('nim-kimi','nvidia','moonshotai/kimi-k3.1-pro','kimi-k3.1-pro','EQUIZ_NVIDIA_API_KEY'),
    Model('nim-glm','nvidia','z-ai/glm-5.3','glm5.3','EQUIZ_NVIDIA_API_KEY'),
)}
ORIENTATIONS={'concepts','calcul','analyse','application','algo','grammaire','vocabulaire','comprehension'}
LANGUAGES={'fr','en','ar'}

# Only the pair already exercised in the site starts enabled. Every new role,
# orientation and language must be reviewed by a human before enabling it.
DEFAULT={'author':{'qwen':{'orientations':sorted(ORIENTATIONS),'languages':sorted(LANGUAGES)}},
         'judge':{'oss120':{'orientations':sorted(ORIENTATIONS),'languages':sorted(LANGUAGES)}}}

def approved():
    raw=os.environ.get('EQUIZ_ADAPTIVE_APPROVALS','')
    cfg=json.loads(raw) if raw else DEFAULT
    if not isinstance(cfg,dict) or set(cfg)!={'author','judge'}:raise ValueError('approval roles')
    for role,rows in cfg.items():
        if not isinstance(rows,dict) or not rows:raise ValueError('empty approval role')
        for alias,scope in rows.items():
            if alias not in MODELS or not isinstance(scope,dict) or set(scope)!={'orientations','languages'}:raise ValueError('invalid approval')
            for field,allowed in [('orientations',ORIENTATIONS),('languages',LANGUAGES)]:
                if not isinstance(scope[field],list) or not scope[field] or not set(scope[field])<=allowed:raise ValueError('invalid approval scope')
    return cfg

def allowed_provider(m):
    # Explicit operator confirmation of free account and of data authorization per provider.
    return (os.environ.get('EQUIZ_FREE_ONLY_'+m.provider.upper())=='1' and bool(os.environ.get(m.keyvar)) and
            (m.provider!='cloudflare' or bool(re.fullmatch(r'[a-fA-F0-9]{32}',os.environ.get('EQUIZ_CF_ACCOUNT_ID','')))))

class RemoteError(APIError):
    def __init__(self,status,reason,scope,delay):
        super().__init__(status,reason);self.scope=scope;self.delay=delay

def retry_seconds(headers):
    raw=headers.get('retry-after','')
    try:
        n=float(raw)
        return max(0,n) if math.isfinite(n) else None
    except ValueError:
        try:return max(0,parsedate_to_datetime(raw).timestamp()-time.time())
        except Exception:return None

def error_for(r,m):
    status=r.status_code; txt=r.text.lower(); retry=retry_seconds(r.headers)
    if status==429:
        daily=any(x in txt for x in ('per day','daily','tokens per day','requests per day','tokens_per_day','requests_per_day'))
        # Groq documents model-specific limits. Only rotate inside Groq if the
        # response explicitly identifies the limited model, never on unknown scope.
        model_specific=m.provider=='groq' and m.model.lower() in txt and 'model' in txt
        scope=m.alias if model_specific else m.provider
        reason=('QUOTA_DAILY_TOKENS' if 'token' in txt else 'QUOTA_DAILY_REQUESTS') if daily else 'QUOTA_UNKNOWN'
        return RemoteError(429,reason,scope,max(1,retry if retry is not None else (86400 if daily else 60)))
    if status in (401,402,403):return RemoteError(status,'API_ACCESS_OR_BILLING',m.provider,3600)
    if status in (400,404,422):return RemoteError(status,'API_MODEL_OR_SCHEMA',m.alias,600)
    return RemoteError(status,'API_HTTP_'+str(status),m.alias,max(5,retry if retry is not None else 20))

class AdaptiveJournal(SafeJournal):
    def __init__(self):super().__init__();self.events=Counter();self.tokens=Counter();self.accepted=0
    def write(self,kind,**data):
        super().write(kind,**data)
        if kind=='accepted':
            with self.lock:self.accepted+=1
        elif kind=='rejections':
            why=str(data.get('reason','')).lower()
            cat=('DUPLICATE' if 'duplicate' in why else 'SCIENTIFIC' if any(x in why for x in ('audit:', 'disagreement','deterministic','equivalent','numeric plan','execution failed')) else 'STRUCTURE_OR_LANGUAGE')
            with self.lock:self.events['validation:'+cat]+=1
    def event(self,alias,reason,tokens=0):
        with self.lock:self.events[alias+':'+reason]+=1;self.tokens[alias]+=tokens
    def model_outcome(self,c,accepted):
        with self.lock:
            for role in ('author','judge'):
                for alias in c.get('_used_'+role,()):
                    self.events[alias+':'+role+(':accepted' if accepted else ':rejected')]+=1
    def summary(self):
        with self.lock:return {'accepted':self.accepted,'events':dict(self.events),'tokens':dict(self.tokens)}

class Pool:
    def __init__(self,journal,deadline,client=None,config=None,state=None,max_calls=80):
        self.journal=journal;self.deadline=deadline;self.config=approved() if config is None else config
        self.client=client or httpx.Client(timeout=httpx.Timeout(35,connect=10),follow_redirects=False)
        self.owns=client is None;self.lock=threading.RLock();self.inflight=set();self.calls=0;self.max_calls=max_calls
        self.state=Path(state) if state else None;self.cooldowns={};self.last_error={};self.invalid_counts=Counter();self.pilot_uses=Counter()
        if self.state:
            try:
                obj=json.loads(self.state.read_text(encoding='utf8'))
                for k,v in obj.items():
                    if k not in set(MODELS)|{m.provider for m in MODELS.values()}:continue
                    until=float(v['until']) if isinstance(v,dict) else float(v)
                    if until<=time.time():continue
                    self.cooldowns[k]=until
                    if isinstance(v,dict):
                        reason=v.get('reason','API_COOLDOWN'); status=int(v.get('status',503))
                        if reason not in ('QUOTA_DAILY_TOKENS','QUOTA_DAILY_REQUESTS','QUOTA_UNKNOWN','API_ACCESS_OR_BILLING','API_MODEL_OR_SCHEMA','API_NETWORK') and not re.fullmatch(r'API_HTTP_[0-9]{3}',reason):reason='API_COOLDOWN'
                        self.last_error[k]=RemoteError(status,reason,k,until-time.time())
            except FileNotFoundError:pass
            except (ValueError,OSError,TypeError,AttributeError):raise APIError(503,'API_COOLDOWN_STATE_INVALID')
    def close(self):
        if self.owns:self.client.close()
    def defer(self,err):
        with self.lock:
            self.cooldowns[err.scope]=max(self.cooldowns.get(err.scope,0),time.time()+err.delay)
            self.last_error[err.scope]=err
            if self.state:
                tmp=self.state.with_suffix('.tmp')
                saved={k:{'until':v,'status':self.last_error[k].status if k in self.last_error else 503,'reason':self.last_error[k].reason if k in self.last_error else 'API_COOLDOWN'} for k,v in self.cooldowns.items() if v>time.time()}
                tmp.write_text(json.dumps(saved),encoding='utf8');os.replace(tmp,self.state)
    def eligible(self,role,orientation,lang,excluded):
        rows=[MODELS[a] for a,s in self.config[role].items() if orientation in s['orientations'] and lang in s['languages'] and MODELS[a].identity not in excluded and allowed_provider(MODELS[a])]
        # In expanded pilot configurations, keep the V1 pair first while
        # preferring specialist fallback families. Small explicit configs keep their ordering.
        if len(self.config[role])>4:
            preferred = {
                'concepts':('oss20','gemma4','gemini','nemotron'),
                'calcul':('deepseek','oss120','nemotron3-ultra','qwen'),
                'analyse':('deepseek','nemotron3-ultra','oss120','qwen'),
                'application':('qwen','deepseek','gemini','oss120'),
                'algo':('deepseek','kimi','glm','qwen','oss120'),
                'grammaire':('gemma4','gemini','qwen'),
                'vocabulaire':('gemma4','gemini','qwen'),
                'comprehension':('gemini','gemma4','kimi','qwen'),
            }.get(orientation,())
            primary='qwen' if role=='author' else 'oss120'
            def rank(m):
                return (-1 if m.alias==primary else next((i for i,p in enumerate(preferred) if m.identity.startswith(p)),len(preferred)),
                        m.alias=='router-lightning')
            rows.sort(key=rank)
        return rows
    def reserve(self,role,orientation,lang,excluded,attempted,authored=frozenset(),candidate_id=None):
        # Preserve priority ordering; defer blocked models. Prefer a different
        # provider for the judge where it is already qualified, not a weaker model.
        candidates=self.eligible(role,orientation,lang,excluded)
        if not candidates:raise APIError(503,'API_NO_INDEPENDENT_MODEL')
        while True:
            with self.lock:
                if time.monotonic()>=self.deadline or self.calls>=self.max_calls:raise APIError(503,'API_BUDGET_EXHAUSTED')
                now=time.time(); delays=[]
                ordered=candidates
                # Keep an already involved author for multi-step Question First.
                # A small share of candidates in an expanded pilot explores other
                # available specialists; the remaining candidates keep priority order.
                if len(self.config[role])>4:
                    if authored:
                        ordered=sorted(candidates,key=lambda m:m.identity not in authored)
                    elif type(candidate_id) is int and candidate_id%4==0 and len(candidates)>1:
                        primary=candidates[0]
                        alts=candidates[1:4]
                        alts=sorted(alts,key=lambda m:self.pilot_uses[role,m.alias])
                        ordered=alts+[primary]+candidates[4:]
                for m in ordered:
                    if m.alias in attempted:continue
                    # Avoid author choices that leave no independent approved judge.
                    if role=='author' and not self.eligible('judge',orientation,lang,set(authored)|{m.identity}):continue
                    until=max(self.cooldowns.get(m.alias,0),self.cooldowns.get(m.provider,0))
                    if until>now:delays.append(until-now);continue
                    if m.alias in self.inflight:delays.append(.2);continue
                    self.inflight.add(m.alias);self.calls+=1;self.pilot_uses[role,m.alias]+=1;return m
                if not delays or min(delays)>min(65,self.deadline-time.monotonic()-1):
                    errs=[self.last_error.get(k) for m in candidates for k in (m.alias,m.provider)]
                    if any(e and e.status==429 for e in errs):raise APIError(429,next(e.reason for e in errs if e and e.status==429))
                    raise APIError(503,'API_NO_AVAILABLE_MODEL')
                wait=max(.1,min(delays))
            time.sleep(min(wait,1))
    def release(self,m):
        with self.lock:self.inflight.discard(m.alias)
    def call(self,m,role,task,instruction,payload,fields,temp):
        spec=schema(fields);prompt=instruction+'\nReturn JSON conforming to this schema:\n'+json.dumps(spec,ensure_ascii=False)+'\nDATA JSON:\n'+json.dumps(payload,ensure_ascii=False)
        limit=token_limit(task,fields,payload)+(1300 if role=='judge' else 500)
        key=os.environ[m.keyvar]; headers={'Authorization':'Bearer '+key}
        body={'model':m.model,'messages':[{'role':'system','content':SYSTEM},{'role':'user','content':prompt}],'temperature':temp,'max_tokens':limit,'stream':False}
        if m.provider=='groq':
            url=GROQ_URL;body['max_completion_tokens']=body.pop('max_tokens');body['response_format']={'type':'json_object'}
            if m.identity.startswith('oss'):body.update(reasoning_effort='medium' if role=='judge' else 'low',include_reasoning=False)
            else:body.update(reasoning_effort='none',reasoning_format='hidden')
        elif m.provider=='google':
            url='https://generativelanguage.googleapis.com/v1beta/models/'+m.model+':generateContent';headers={'x-goog-api-key':key}
            body={'contents':[{'role':'user','parts':[{'text':SYSTEM+'\n'+prompt}]}],'generationConfig':{'temperature':temp,'maxOutputTokens':limit}}
            if m.alias=='gemini':body['generationConfig']['responseMimeType']='application/json'
        elif m.provider=='router':
            url=ROUTER_URL
            if not m.model.endswith(':free'):raise APIError(403,'API_PAID_MODEL_DENIED')
            body['provider']={'max_price':{'prompt':0,'completion':0},'allow_fallbacks':True}
        elif m.provider=='cloudflare':
            url='https://api.cloudflare.com/client/v4/accounts/'+os.environ['EQUIZ_CF_ACCOUNT_ID']+'/ai/v1/chat/completions'
            body['options']={'rejectIfBusy':True}
        else:url='https://integrate.api.nvidia.com/v1/chat/completions'
        start=time.monotonic(); tokens=0
        try:
            remaining=self.deadline-start
            if remaining<=0:raise APIError(503,'API_DEADLINE')
            try:r=self.client.post(url,headers=headers,json=body,timeout=min(45 if m.provider in ('router','nvidia') else 35,remaining))
            except httpx.HTTPError as exc:raise RemoteError(503,'API_NETWORK',m.alias,20) from exc
            if r.status_code!=200:raise error_for(r,m)
            try:
                d=r.json()
                if not isinstance(d,dict) or d.get('error') or d.get('success') is False:raise ValueError('provider error')
                if m.provider=='google':
                    c=d['candidates'][0];raw=''.join(p.get('text','') for p in c['content']['parts'] if not p.get('thought'));stop=c.get('finishReason')=='STOP';tokens=d.get('usageMetadata',{}).get('totalTokenCount',0)
                else:
                    c=d['choices'][0];raw=c['message']['content'];stop=c.get('finish_reason')=='stop';tokens=d.get('usage',{}).get('total_tokens',0)
                    # Prevent silently substituted models on the routing service.
                    if m.provider=='router' and d.get('model') not in (m.model,m.model.removesuffix(':free')):raise ValueError('unexpected routed model')
                if not stop or not isinstance(raw,str) or not raw.strip():raise ValueError('incomplete response')
                raw=raw.strip()
                if raw.startswith('```') and raw.endswith('```'):raw=re.sub(r'^```(?:json)?\s*|\s*```$','',raw,flags=re.I)
                value=parse_output(raw,fields)
            except (ValueError,TypeError,KeyError,IndexError,AttributeError) as exc:raise Invalid('invalid structured output') from exc
            self.journal.event(m.alias,'ok',tokens if type(tokens) is int else 0)
            self.journal.event(m.alias,role+'_ok')
            with self.journal.lock:self.journal.events[m.alias+':'+role+'_ms']+=round(1000*(time.monotonic()-start))
            return value
        finally:self.journal.write('model_calls',gpu=0 if role=='author' else 1,interval=[start,time.monotonic()])

class Worker:
    def __init__(self,pool,role,lang):self.pool=pool;self.role=role;self.lang=lang;self.c=None
    def begin_candidate(self,c):self.c=c
    def end_candidate(self):self.c=None
    def ask(self,task,instruction,payload,fields,temp=.35):
        if self.c is None:raise APIError(503,'API_CANDIDATE_MISSING')
        c=self.c; own=c.setdefault('_models_'+self.role,set());other=c.setdefault('_models_'+('judge' if self.role=='author' else 'author'),set())
        attempted=set(); last=None; invalid=False
        while True:
            try:m=self.pool.reserve(self.role,c['orientation'],self.lang,set(other),attempted,set(own),c.get('id'))
            except APIError:
                if last and not invalid:raise last
                if invalid:raise Invalid('invalid structured output')
                raise
            attempted.add(m.alias)
            # Record all models exposed to this candidate, including failed requests.
            own.add(m.identity)
            try:
                result=self.pool.call(m,self.role,task,instruction,payload,fields,temp)
                c.setdefault('_used_'+self.role,set()).add(m.alias)
                return result
            except RemoteError as e:
                last=e;self.pool.defer(e);self.pool.journal.event(m.alias,e.reason)
                # Permit the same endpoint once after a short explicit cooldown if
                # no alternate exists; the global deadline/call cap remains binding.
                if e.delay<=65 and len(attempted)==1 and not c.get('_retry_'+self.role+task):
                    c['_retry_'+self.role+task]=True;attempted.discard(m.alias)
            except Invalid:
                invalid=True;self.pool.journal.event(m.alias,'INVALID_JSON')
                # Format errors can try another transport; not a pedagogical repair.
            finally:self.pool.release(m)
