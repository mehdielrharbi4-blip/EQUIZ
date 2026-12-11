"""Local GGUF worker with native model chat template, isolated CUDA device and raw trace."""
import os, json, queue, time, multiprocessing as mp, subprocess, re
from simple import Invalid, WorkerFailure
from engine import schema as legacy_schema, validate as legacy_validate, SYSTEM
from context_quality import notation_problem

def schema(fields):
    result=legacy_schema(fields)
    for name,spec in fields.items():
        if isinstance(spec,dict):result['properties'][name]=spec
    return result

def validate(value,fields):
    if not isinstance(value,dict) or set(value)!=set(fields):raise Invalid('wrong JSON keys')
    array_fields={k:v for k,v in fields.items() if isinstance(v,dict)}
    plain={k:v for k,v in fields.items() if k not in array_fields}
    result=legacy_validate({k:value[k] for k in plain},plain)
    for k,spec in array_fields.items():
        v=value[k]; allowed=spec['items']['enum']
        if not isinstance(v,list) or not spec['minItems']<=len(v)<=spec['maxItems'] or any(not isinstance(x,str) or x not in allowed for x in v) or len(set(v))!=len(v):
            raise Invalid('invalid option list '+k)
        result[k]=v
    return result

def token_limit(task,fields,payload=None):
    # Output length limits, not total candidate/call budgets. Longer reading and code tasks remain possible.
    if task in ('answer_first','repair') and 'execution' not in fields:return 850 if (payload or {}).get('orientation')=='comprehension' else 600
    if task in ('solve','repair'):return 850
    if task=='question_first':return 550
    if task in ('blind_audit','judge_preflight'):return 500
    return 550

# Repair only identifiable TeX command escapes in JSON string values, not mathematical content.
# Preserve already escaped backslashes, valid JSON unicode escapes, and ordinary newline/tab escapes.
TEX_COMMANDS = frozenset("frac tfrac dfrac text textbf textit theta Theta tau times tan to top bot beta bar begin boldsymbol bmod nabla neq ne notin nu newline rho right rangle rceil rfloor rbrace rm overline underline underbrace alpha gamma Gamma delta Delta epsilon varepsilon zeta eta iota kappa lambda Lambda mu pi Pi varpi sigma Sigma varphi phi Phi psi Psi omega Omega mathbb mathbf mathcal mathrm mathit operatorname sqrt sum prod int iint in infty le leq ge geq cdot cdots ldots dots lim log exp sin cos max min sup inf forall exists implies iff Rightarrow Leftarrow Leftrightarrow rightarrow leftarrow leftrightarrow subset subseteq supset supseteq cup cap bigcup bigcap perp parallel left langle lceil lfloor lbrace end partial pm mp approx equiv sim simeq colon cases vec hat widehat tilde widetilde binom circ oplus otimes quad qquad hspace vspace displaystyle".split())

def repair_math_json(raw):
    out=[]; i=0; inside=False
    while i<len(raw):
        ch=raw[i]
        if ch=='"':inside=not inside;out.append(ch);i+=1;continue
        if inside and ch=='\\' and i+1<len(raw):
            following=raw[i+1]
            if following in ('\\','"','/'):
                out.append(raw[i:i+2]);i+=2;continue
            if following in ('(',')','[',']'):
                out.append('\\\\'+following);i+=2;continue
            # A valid JSON unicode escape is data, not LaTeX.
            if following=='u' and re.match(r'u[0-9a-fA-F]{4}',raw[i+1:]):
                out.append(raw[i:i+6]);i+=6;continue
            m=re.match(r'[A-Za-z]+',raw[i+1:])
            if m and m.group() in TEX_COMMANDS:
                out.append('\\\\'+m.group());i+=1+len(m.group());continue
            out.append(raw[i:i+2]);i+=2;continue
        out.append(ch);i+=1
    return ''.join(out)

def parse_output(raw,fields):
    # Normalization is applied once before parsing. Keep raw response in journal.
    value=json.loads(repair_math_json(raw))
    if isinstance(value,dict) and any(isinstance(v,str) and notation_problem(v) for v in value.values()):
        raise Invalid('unrecoverable control character in output')
    return validate(value,fields)

def work(uuid,model,ctx,chat_format,inq,outq):
    os.environ['CUDA_DEVICE_ORDER']='PCI_BUS_ID';os.environ['CUDA_VISIBLE_DEVICES']=uuid
    try:
        from llama_cpp import Llama,llama_supports_gpu_offload
        if not llama_supports_gpu_offload():raise RuntimeError('CUDA offload unavailable')
        kw=dict(model_path=model,n_gpu_layers=-1,n_ctx=ctx,n_batch=256,n_threads=3,verbose=False)
        if chat_format:kw['chat_format']=chat_format
        llm=Llama(**kw);outq.put(('ready',True,os.getpid(),None))
        while True:
            req=inq.get()
            if req is None:return
            ident,messages,fields,seed,temp,tokens=req;s=time.monotonic()
            try:
                r=llm.create_chat_completion(messages=messages,response_format={'type':'json_object','schema':schema(fields)},seed=seed,temperature=temp,max_tokens=tokens)
                choice=r['choices'][0];outq.put((ident,True,dict(raw=choice['message']['content'],finish=choice.get('finish_reason'),usage=r.get('usage',{})),[s,time.monotonic()]))
            except Exception as e:outq.put((ident,False,repr(e),[s,time.monotonic()]))
    except BaseException as e:outq.put(('ready',False,repr(e),None))

class GPU:
    def __init__(self,gpu,uuid,model,journal,seed,timeout=120,ctx=4096,chat_format=None):
        self.gpu=gpu;self.uuid=uuid;self.journal=journal;self.seed=seed;self.timeout=timeout;self.count=0
        c=mp.get_context('spawn');self.i=c.Queue(1);self.o=c.Queue(1);self.p=c.Process(target=work,args=(uuid,str(model),ctx,chat_format,self.i,self.o),daemon=True);self.p.start()
    def recv(self,ident,timeout):
        deadline=time.monotonic()+timeout
        while time.monotonic()<deadline:
            try:r=self.o.get(timeout=min(1,max(.01,deadline-time.monotonic())))
            except queue.Empty:
                if not self.p.is_alive():raise WorkerFailure(f'GPU {self.gpu} exited')
                continue
            if r[0]!=ident:raise WorkerFailure('response ID mismatch')
            return r
        self.p.terminate();raise WorkerFailure(f'GPU {self.gpu} timeout')
    def ready(self):
        _,ok,pid,_=self.recv('ready',240)
        if not ok:raise WorkerFailure(str(pid))
        return pid
    def ask(self,task,instruction,payload,fields,temperature=.35):
        self.count+=1;ident=self.count
        print(f'GPU{self.gpu} {task} START call={ident}',flush=True)
        messages=[{'role':'system','content':SYSTEM},{'role':'user','content':instruction+'\nDATA JSON:\n'+json.dumps(payload,ensure_ascii=False)}]
        self.i.put((ident,messages,fields,(self.seed+ident+self.gpu*100000)%2147483647,temperature,token_limit(task,fields,payload)),timeout=5)
        _,ok,r,interval=self.recv(ident,self.timeout)
        self.journal.write('model_calls',gpu=self.gpu,task=task,input=payload,instruction=instruction,response=r,ok=ok,interval=interval)
        if not ok:raise WorkerFailure(str(r))
        if r.get('finish')=='length':raise Invalid('truncated model JSON')
        try:return parse_output(r['raw'],fields)
        except (ValueError,TypeError) as e:raise Invalid('invalid structured output: '+str(e)) from e
    def close(self):
        if self.p.is_alive():
            try:self.i.put(None,timeout=1)
            except queue.Full:pass
            self.p.join(4)
        if self.p.is_alive():self.p.terminate();self.p.join(4)
        if self.p.is_alive():self.p.kill();self.p.join()
        self.i.cancel_join_thread();self.o.cancel_join_thread();self.i.close();self.o.close()

def devices():
    rows=[x.split(', ') for x in subprocess.check_output(['nvidia-smi','--query-gpu=uuid,name','--format=csv,noheader'],text=True).strip().splitlines()]
    if len(rows)!=2 or any('T4' not in x[1] for x in rows):raise RuntimeError('Two T4 required')
    apps=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid,gpu_uuid','--format=csv,noheader'],text=True)
    if any(x.split(',')[0].strip().isdigit() for x in apps.splitlines()):raise RuntimeError('Stop previous GPU jobs first')
    return rows

def verify_mapping(workers,pids,rows):
    apps=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid,gpu_uuid','--format=csv,noheader'],text=True)
    observed={tuple(x.strip() for x in r.split(',')) for r in apps.splitlines()}
    if any((str(pid),row[0]) not in observed for pid,row in zip(pids,rows)):raise RuntimeError('GPU PID/UUID assignment unconfirmed')

class ServerGPU:
    """Same worker interface, modern llama-server on loopback only. No external inference."""
    def __init__(self,gpu,uuid,model,journal,seed,timeout=120,ctx=8192,chat_format=None):
        import socket, pathlib, urllib.request
        self.gpu=gpu;self.uuid=uuid;self.journal=journal;self.seed=seed;self.timeout=timeout;self.count=0
        self.opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        self.url=f'http://127.0.0.1:{port}'
        env=os.environ.copy();env['CUDA_DEVICE_ORDER']='PCI_BUS_ID';env['CUDA_VISIBLE_DEVICES']=uuid
        binary=pathlib.Path(env['EQUIZ_LLAMA_SERVER']).resolve(strict=True)
        self.logpath=journal.root/f'gpu{gpu}_server.log';self.log=self.logpath.open('wb')
        cmd=[str(binary),'--model',str(model),'--host','127.0.0.1','--port',str(port),'--n-gpu-layers','999','--ctx-size',str(ctx),'--parallel','1','--threads','3','--batch-size','256','--jinja','--reasoning','off']
        if chat_format:cmd.extend(['--chat-template',chat_format])
        try:self.p=subprocess.Popen(cmd,env=env,stdout=self.log,stderr=subprocess.STDOUT)
        except BaseException:self.log.close();raise
    def _json(self,path,payload=None,timeout=5):
        import urllib.request
        req=urllib.request.Request(self.url+path,data=None if payload is None else json.dumps(payload,ensure_ascii=False).encode(),headers={'Content-Type':'application/json'})
        with self.opener.open(req,timeout=timeout) as r:return json.load(r)
    def ready(self):
        deadline=time.monotonic()+300
        while time.monotonic()<deadline:
            if self.p.poll() is not None:raise WorkerFailure(f'GPU {self.gpu} server exited; see {self.logpath}')
            try:
                if self._json('/health').get('status')=='ok':return self.p.pid
            except (OSError,ValueError):pass
            time.sleep(.5)
        self.close();raise WorkerFailure(f'GPU {self.gpu} server startup timeout; see {self.logpath}')
    def ask(self,task,instruction,payload,fields,temperature=.35):
        self.count+=1;ident=self.count
        print(f'GPU{self.gpu} {task} START call={ident}',flush=True)
        messages=[{'role':'system','content':SYSTEM},{'role':'user','content':instruction+'\nDATA JSON:\n'+json.dumps(payload,ensure_ascii=False)}]
        req=dict(messages=messages,response_format={'type':'json_object','schema':schema(fields)},seed=(self.seed+ident+self.gpu*100000)%2147483647,temperature=temperature,max_tokens=token_limit(task,fields,payload),stream=False)
        start=time.monotonic()
        try:
            result=self._json('/v1/chat/completions',req,self.timeout);choice=result['choices'][0];r=dict(raw=choice['message']['content'],finish=choice.get('finish_reason'),usage=result.get('usage',{}))
        except Exception as e:
            self.journal.write('model_calls',gpu=self.gpu,task=task,input=payload,instruction=instruction,response=repr(e),ok=False,interval=[start,time.monotonic()]);self.close();raise WorkerFailure(f'GPU {self.gpu}: {e}; log {self.logpath}') from e
        self.journal.write('model_calls',gpu=self.gpu,task=task,input=payload,instruction=instruction,response=r,ok=True,interval=[start,time.monotonic()])
        if r['finish']=='length':raise Invalid('truncated model JSON')
        try:return parse_output(r['raw'],fields)
        except (ValueError,TypeError) as e:raise Invalid('invalid structured output: '+str(e)) from e
    def close(self):
        if self.p.poll() is None:
            self.p.terminate()
            try:self.p.wait(timeout=8)
            except subprocess.TimeoutExpired:self.p.kill();self.p.wait()
        self.log.close()


def make_gpu(*args,**kwargs):
    if os.environ.get('EQUIZ_LLAMA_SERVER'):return ServerGPU(*args,**kwargs)
    return GPU(*args,**kwargs)
