"""E-QUIZ: two interchangeable model roles, one repair, three-choice wire contract."""
import json, random, time, sys, re
from logic_checks import unchanged_repair, explicit_verdict, relation_hints
from pathlib import Path
from collections import Counter, deque
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
sys.path.insert(0,str(Path(__file__).resolve().parent/'engine'))
from engine import plan, LANG, PROFILES, Invalid, WorkerFailure
from scientific import equivalence, EQUIVALENT
from resolution import parse_numeric_plan, numeric_proof, code_proof, matches, explanation_conflict
from contract3 import canonical, convert
from context_quality import enrich_pools, language_problem, AUTHOR_RULES, AUDIT_RULES, notation_problem, source_priority, distractor_guidance

CORE={'question':None,'contexte':None,'bonne_reponse':None,'d1':None,'d2':None,'execution_kind':['none','numeric','python'],'execution':None}
DRAFT={'question':None,'contexte':None}
SOLVE={k:v for k,v in CORE.items() if k not in DRAFT}
FACT={k:v for k,v in CORE.items() if k not in ('execution_kind','execution')}
# Private per-option check first, then all correct IDs, then the student explanation.
AUDIT={'analyse_options':None,'reponses_correctes':{'type':'array','items':{'type':'string','enum':['A','B','C']},'minItems':0,'maxItems':3},'explication':None}

def audit_defect(r,expected):
    keys=r.get('reponses_correctes')
    if not isinstance(keys,list) or any(k not in ('A','B','C') for k in keys) or len(set(keys))!=len(keys):
        return 'audit: invalid option list'
    check=explicit_verdict(r.get('analyse_options'))
    if check is not None and keys and ('U' in check.values() or set(keys)!={k for k,v in check.items() if v=='V'}):
        return 'audit: inconsistent private verdict and correct options'
    if not keys:return 'audit: no valid unique question or uncertainty'
    if len(keys)>1:return 'audit: multiple correct options '+','.join(keys)
    if keys[0]!=expected:return 'author/judge answer disagreement'
    return None
ANSWER_FIRST={'concepts','vocabulaire','comprehension'}
OPTIONS=('bonne_reponse','d1','d2')

class Rejected(ValueError): pass

def visible(q):return (q.get('contexte','').strip()+'\n\n' if q.get('contexte','').strip() else '')+q['question'].strip()

def data(c,lang):
    i=c['item'];o=c['orientation']
    return dict(source=i['texte_source'],course_context=i.get('course_context',i['texte_source']),context_mode=i.get('context_mode','excerpt_only'),notion=i.get('notion',''),orientation=o,language=LANG[lang],task=PROFILES[o],distractor_hint=distractor_guidance(i,o))

def author(c,lang,worker,j):
    payload=data(c,lang)
    rules=AUTHOR_RULES
    if c.get('hybrid'):
        rules += " Format mathematical expressions within $...$ (or \\( ... \\)); escape backslashes correctly in JSON. Do not reveal the answer in the question or context. Use the context only for essential givens or a reading passage. "
    def ask(task,instruction,payload,fields,temp):
        return worker.ask(task,rules+' CURRENT TASK: '+instruction,payload,fields,temp)
    before=c.get('draft')
    if c['repair']:
        payload.update(previous=before,problem=c['reason'])
        if c.get('audit_feedback'):payload['audit_feedback']=c['audit_feedback']
        text='Correct the specific substantive defect once. If a distractor also answers correctly, replace it with a different misconception using the nearby titles if relevant; preserve the question and correct answer when they are sound. Keep valid parts, course fidelity and orientation. Return the entire corrected QCM. If the source cannot support it, return NA as question.'
        if c['orientation'] in ('concepts','comprehension','vocabulaire'): text+=' Use a fact explicitly supported by the source.'
        if c['orientation'] in ANSWER_FIRST:
            draft=ask('repair',text+' Give a short question, necessary context only, one answer and two distractors.',payload,FACT,.15);draft.update(execution_kind='none',execution='NA')
        else: draft=ask('repair',text+' '+AUTHOR,payload,CORE,.15)
    elif c['orientation'] in ANSWER_FIRST:
        draft=ask('answer_first','Identify one explicit fact in the source (the title is not proof). First establish the correct answer with its necessary conditions, then ask a clear revision question. Use the two distinct wrong-answer constructions from distractor_hint; no equivalent or merely weaker true alternatives. No explanation; keep output concise. Return NA as question if insufficient.',payload,FACT,.35)
        draft.update(execution_kind='none',execution='NA')
    else:
        q=ask('question_first','Construct one solvable question without giving its answer. Include all necessary givens and assumptions. Return NA as question if source insufficient.',payload,DRAFT,.35)
        if q['question'].strip().upper()=='NA':raise Rejected('source insufficient')
        draft=ask('solve','Solve the fixed question without a proposed answer. Return the correct result, two wrong answers using distinct applicable error families, and an execution plan if applicable. Do not explain. '+EXECUTION,dict(payload,**q),SOLVE,.15)
        draft.update(q)
    c['draft']=draft
    if c['repair'] and unchanged_repair(before,draft,c['reason']):
        j.write('drafts',candidate=c['id'],repair=c['repair'],source=c['item']['key'],draft=draft)
        raise Rejected('unchanged substantive repair; do not re-audit')
    j.write('drafts',candidate=c['id'],repair=c['repair'],source=c['item']['key'],draft=draft)
    return draft

EXECUTION=('If numeric computation is feasible return execution_kind=numeric and execution with lines expression: F/S, unit: Pa, F = 50 | N, S = 10 | m**2 (format example only); use actual givens and source law. If the question contains executable bounded Python, return execution_kind=python and the exact visible code in execution. Otherwise execution_kind=none and execution=NA. For symbolic or qualitative reasoning use none.')
AUTHOR=('Give a clear, autonomous question, context (empty if unnecessary), one correct answer and two plausible false alternatives. '
        'Do not copy source metadata. Avoid ambiguous choices, answer hints and invented facts. If numeric computation is feasible return execution_kind=numeric and execution with lines expression: F/S, unit: Pa, F = 50 | N, S = 10 | m**2 (format example only); use actual givens and source law. '
        'If the question contains executable bounded Python, return execution_kind=python and the exact visible code in execution. Otherwise execution_kind=none and execution=NA. For symbolic or qualitative reasoning use none. If insufficient, return NA as question.')

def check_draft(c):
    d=c['draft'];i=c['item'];o=c['orientation']
    if d['question'].strip().upper()=='NA':raise Rejected('source insufficient')
    # Reading questions must carry their own relevant passage; do not overwrite the authored context.
    if o=='comprehension' and not d['contexte'].strip():raise Rejected('missing reading passage')
    lang=c.get('language','fr')
    if language_problem(d['question'],lang,True):raise Rejected('wrong language in question')
    if any(notation_problem(d[k]) for k in ('question','contexte',*OPTIONS,'execution')):raise Rejected('corrupted notation or JSON escape')
    if o is not None and o not in ('vocabulaire','grammaire','comprehension') and any(language_problem(d[k],lang) for k in ('contexte',*OPTIONS)):raise Rejected('wrong language in context/options')
    if not d['question'].strip() or len(visible(d))>6000:raise Rejected('question length')
    opts=[d[k].strip() for k in OPTIONS]
    if c.get('hybrid'):
        from hybrid_quality import check_presentation
        check_presentation(d['question'],d['contexte'],opts,'algo' if o is None and d['execution_kind']=='python' else o, verbatim_context=o is None and bool(d['contexte'].strip()) and d['contexte'].strip() in i['texte_source'])
    if any(not x or x.upper()=='NA' for x in opts) or len({canonical(x) for x in opts})!=3:raise Rejected('duplicate or empty options')
    if all(re.fullmatch(r'[A-Ca-c][.)]?',x) for x in opts):raise Rejected('options are labels, not answers')
    proof=None
    if o is None or o in ('concepts','calcul','algo','analyse','application'):
        # Only mathematical equivalence established by the historical bounded tool.
        for a in range(3):
            for b in range(a):
                if equivalence(opts[a],opts[b])==EQUIVALENT:raise Rejected('provably equivalent options')
    if d['execution_kind']=='numeric':
        try:proof=numeric_proof(parse_numeric_plan(d['execution']),visible(d),i['texte_source'])
        except Exception as e:raise Rejected('numeric plan invalid: '+str(e)) from e
    elif d['execution_kind']=='python':
        code=d['execution'].strip()
        if code not in visible(d):raise Rejected('execution code not visible verbatim')
        try:proof=code_proof(code)
        except Exception as e:raise Rejected('bounded execution failed: '+str(e)) from e
    if proof:
        if not matches(proof,opts[0]):raise Rejected('answer disagrees with deterministic computation')
        if any(matches(proof,x) for x in opts[1:]):raise Rejected('multiple equivalent correct answers')
    c['proof']=proof
    return opts

def audit(c,lang,worker,j,seed):
    opts=check_draft(c)
    d=c['draft']; permutation=list(range(3));random.Random(seed+c['id']*17+c['repair']).shuffle(permutation)
    choices=[opts[k] for k in permutation];idx=permutation.index(0)
    # Neither author's key nor explanation nor claimed calculation is visible to this judge.
    payload=dict({k:v for k,v in data(c,lang).items() if k not in ('task','distractor_hint')},question=d['question'],contexte=d['contexte'],options=dict(zip('ABC',choices)))
    if c['orientation'] in ('concepts','calcul','analyse','application'):
        hints=relation_hints(choices)
        if hints:payload['relation_hints']=hints
    fields=AUDIT
    instruction=AUDIT_RULES
    if c.get('hybrid'):
        fields={**AUDIT,'pedagogie':['ok','reject']}
        instruction += (" Set pedagogie=ok ONLY if the actual skill matches the requested orientation, "
                        "the question assesses a meaningful course fact or reasoning, the visible wording does not "
                        "give the answer away (reading comprehension may include the passage), both distractors "
                        "are plausible distinct misconceptions, and mathematical notation is unambiguous. "
                        "Otherwise pedagogie=reject and briefly explain the defect in explication. "
                        "Use explicit A=V; B=F; C=F style labels with all three choices. Format formulas in the explanation inside $...$.")
    r=worker.ask('blind_audit',instruction,payload,fields,.05)
    if c.get('hybrid') and (r.get('pedagogie')!='ok' or explicit_verdict(r.get('analyse_options')) is None):
        raise Rejected('audit: pedagogical quality or explicit verdict rejected')
    j.write('audits',candidate=c['id'],repair=c['repair'],verdict=r,propositions=choices,author_index=idx)
    defect=audit_defect(r,'ABC'[idx])
    if defect:
        c['audit_feedback']={'options':dict(zip('ABC',choices)), 'reponses_correctes':r.get('reponses_correctes'), 'private_check':r.get('analyse_options')}
        raise Rejected(defect+' | '+r['explication'])
    exp=r['explication'].strip()
    if not exp or exp.upper() in ('NA','OK','VALID','TRUE','CORRECT','YES','OUI') or len(exp)>4000 or explanation_conflict(exp) or language_problem(exp,lang) or notation_problem(exp):raise Rejected('invalid independent explanation')
    if c.get('hybrid') and c['orientation']!='algo':
        from hybrid_quality import notation_ok
        if not notation_ok(exp):raise Rejected('corrupted notation in independent explanation')
    i=c['item']
    q=dict(question=d['question'].strip(),contexte=d['contexte'].strip(),bonne_reponse=choices[idx],explication=exp,orientation=c['orientation'],langue=lang,source_key=i['key'],references=[dict(document_id=i['doc_id'],item_id=i['item_id'],page=i['page'],chapitre_id=i['chapitre_id'],extrait=i['texte_source'])],propositions=choices,index_bonne_reponse=idx,verification='v42_independent_resolution_and_audit')
    if c['proof']:q['proof']=c['proof']
    return q

def run(body,author_worker,audit_worker,j,simulation=False, *, quota_override=None, on_accept=None):
    if set(body) not in ({'kb','selected','language','seed'},{'kb','selected','language','seed','history'}):raise Invalid('request keys')
    kb,selected,lang,seed=(body[k] for k in ('kb','selected','language','seed'))
    if kb.get('provenance')!='equiz-course-knowledge' or lang not in LANG or type(seed) is not int or not isinstance(selected,list) or len(set(selected))!=len(selected):raise Invalid('request contract')
    if any(d.get('module_id',kb.get('module_id'))!=kb.get('module_id') for d in kb['documents']):raise Invalid('cross module snapshot')
    order,pools,quota=plan(kb,selected,selected,10,seed)
    hybrid = quota_override is not None
    if hybrid:
        if (not isinstance(quota_override,dict) or not set(quota_override)<=set(selected)
                or any(type(v) is not int or v<0 or v>10 for v in quota_override.values())
                or not 1<=sum(quota_override.values())<=10):
            raise Invalid('invalid internal quota')
        quota=Counter({o:v for o,v in quota_override.items() if v})
        order=[o for o in order if o in quota]
    target=sum(quota.values())
    enrich_pools(kb,pools)
    history=body.get('history',[])
    if not isinstance(history,list) or len(history)>100 or any(not isinstance(q,dict) or not all(isinstance(q.get(k),str) for k in ('question','contexte','source_key','orientation')) for q in history):raise Invalid('invalid history')
    seen={canonical(visible(q)) for q in history};used=Counter(q['source_key'] for q in history)
    rng=random.Random(seed)
    for o in order:rng.shuffle(pools[o])
    def priority(i):
        # Preserve diversity across history, rank obvious source quality ahead of random tie order.
        meta,weak,cut=source_priority(i)
        return (meta,used[i['key']],weak,cut)
    def refill(o):return deque(sorted(pools[o],key=priority))
    pending={};queues={o:refill(o) for o in order};accepted=[];counts=Counter();inflight=Counter();last_pass=Counter();serial=0;stats=Counter();start=time.monotonic();error=None
    def next_candidate():
        nonlocal serial
        for o in sorted(order,key=lambda o:(counts[o]+inflight[o],order.index(o))):
            if counts[o]+inflight[o]>=quota[o]:continue
            if not queues[o] and not inflight[o] and counts[o]>last_pass[o]:
                last_pass[o]=counts[o];queues[o]=refill(o)
            if not queues[o]:continue
            active={c['item']['key'] for c,_ in pending.values()}
            i=min(queues[o],key=lambda i:(i['key'] in active,priority(i)));queues[o].remove(i)
            serial+=1;inflight[o]+=1;stats['candidates']+=1
            j.write('candidates',candidate=serial,source=i['key'],orientation=o)
            print('CANDIDATE',serial,o,flush=True)
            return dict(id=serial,item=i,orientation=o,repair=0,language=lang,hybrid=hybrid)
        return None
    def log_reject(c,why):
        stats['rejected_attempts']+=1;j.write('rejections',candidate=c['id'],source=c['item']['key'],repair=c['repair'],reason=why,draft=c.get('draft'))
        print('REJECT',c['id'],why[:170],flush=True)
    # Exactly one lane per model; at most three in-flight candidates to avoid a long queue.
    with ThreadPoolExecutor(max_workers=1) as gen, ThreadPoolExecutor(max_workers=1) as judge:
        def execute(c,stage):
            worker=author_worker if stage=='author' else audit_worker
            begin=getattr(worker,'begin_candidate',None)
            if begin:begin(c)
            try:
                return author(c,lang,worker,j) if stage=='author' else audit(c,lang,worker,j,seed)
            finally:
                end=getattr(worker,'end_candidate',None)
                if end:end()
        def submit(c,stage):
            f=gen.submit(execute,c,stage) if stage=='author' else judge.submit(execute,c,stage)
            pending[f]=(c,stage)
        while len(accepted)<target:
            while len(pending)<3 and not error and sum(s=='author' for c,s in pending.values())<1:
                c=next_candidate()
                if c is None:break
                submit(c,'author')
            if not pending:break
            done,_=wait(tuple(pending),return_when=FIRST_COMPLETED)
            for f in sorted(done,key=lambda f:pending[f][0]['id']):
                c,stage=pending.pop(f);o=c['orientation']
                try:
                    value=f.result()
                    if error and (not hybrid or stage=="author"):inflight[o]-=1;continue
                    if stage=='author':submit(c,'audit');continue
                    key=canonical(visible(value))
                    if key in seen:raise Rejected('duplicate question in current quiz/history')
                    if hybrid:
                        value['validation']={'policy':'hybrid-v3.0','author':sorted(c.get('_models_author',())),
                                             'judge':sorted(c.get('_models_judge',()))}
                    if on_accept is not None:
                        on_accept(value)
                    seen.add(key);accepted.append(value);counts[o]+=1;used[c['item']['key']]+=1;inflight[o]-=1;stats['accepted']+=1
                    value['id']=f'q{len(accepted):02}';j.write('accepted',**value)
                    if hasattr(j,'model_outcome'):j.model_outcome(c,True)
                    print(f'ACCEPTED {len(accepted)}/10 at {time.monotonic()-start:.1f}s',flush=True)
                except (Rejected,Invalid,ValueError) as e:
                    log_reject(c,str(e))
                    if hasattr(j,'model_outcome'):j.model_outcome(c,False)
                    if not error and c['repair']==0 and not any(x in str(e) for x in ('source insufficient','duplicate question','truncated model JSON','wrong JSON keys')) and c.get('draft') is not None:
                        c['repair']=1;c['reason']=str(e);stats['repairs']+=1;submit(c,'author')
                    else:inflight[o]-=1;stats['abandoned']+=1
                except Exception as e:
                    error=f'{type(e).__name__}: {e}';inflight[o]-=1;j.write('technical_error',candidate=c['id'],error=error)
            if error and not pending:break
    complete=len(accepted)==target and counts==quota and not error
    result=dict(complete=complete,simulation=simulation,status='success' if complete else 'partial',option_count=3,questions=accepted,stats=dict(stats,elapsed_s=time.monotonic()-start,quota=dict(quota),counts=dict(counts),stop='complete' if complete else error or 'source_sweep_no_progress',**j.timing()))
    if complete and not simulation and not hybrid:
        try:convert(result,kb,selected,lang,[visible(q) for q in history])
        except ValueError as e:result.update(complete=False,status='partial');result['stats']['stop']='contract: '+str(e)
    return result
