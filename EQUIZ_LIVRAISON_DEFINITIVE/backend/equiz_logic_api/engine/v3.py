"""E-QUIZ V3 pilot: author GPU0, reviewer/repair GPU1, fixed ten. No network."""
import json, hashlib, random, re, time, unicodedata, signal, sys
from pathlib import Path
from collections import Counter
from difflib import SequenceMatcher
from engine import (Local, Journal, Invalid, WorkerFailure, atomic, plan, select_documents,
                    load_items, structured_calculation, lexical_task, Builder, LANG, PROFILES, write_audit)
from scientific import equivalence, exact_key, numeric_value, equal_num, same_equation_relation
from pedagogy import EXPLANATION, GENERAL, subject_guidance, brief_numeric, explanation_problem, orientation_guidance

# Prompts are teaching protocols, not a question bank. Examples contain no reusable course answers.
P={
'concepts':('Test a definition or necessary property. Ask directly about the concept, without copying the passage into the question. No invented numerical scenario. Do not ask the name already in the question.', 'Use confusion with neighboring definitions or properties, not nonsense. If the concept specifies one quantity that stays constant, use two other quantities.'),
'calcul':('Construct a real computation using the explicit course relation. Include every given, condition and unit. Never invent a law or infer missing physical assumptions. Give a brief course-based explanation.', 'Use a wrong operation, sign, coefficient or conversion. Options must be numeric values with compatible units or comparable symbolic expressions.'),
'analyse':('Ask for a deduction from the course. State fixed quantities and conditions. Ask which result follows, not for a definition.', 'Reverse the implication, ignore a condition, or draw a different incorrect conclusion.'),
'application':('Create a concrete new situation to which the course rule applies. Include enough data; test application rather than recall.', 'Apply the rule incorrectly or choose a related but inapplicable rule.'),
'algo':('Ask about a concrete algorithm trace or behavior. Include complete code/pseudocode and inputs in the visible context. Do not assume undefined variables.', 'Use realistic off-by-one, wrong branch, wrong index or accumulator errors.'),
'grammaire':('Ask to apply the specific grammar rule to a new example. Preserve the language being studied; use the requested UI language for instructions/explanation.', 'Use incorrect agreement, conjugation or syntax that a learner might choose; exclude alternative valid constructions.'),
'vocabulaire':('Ask the meaning or translation in the explicit source/target language and domain. Never require a term not supported by the course.', 'Use distinct related terms in the target language, never valid synonyms for the given context.'),
'comprehension':('Ask about a detail or inference from the exact passage shown. Do not ask a question with multiple defensible interpretations.', 'Misread a detail, reverse roles, or give a plausible but contradicted inference.')}
CORE={'question':None,'contexte':None,'bonne_reponse':None,'explication':None}
D_FIELDS={'d1':None,'d2':None}
COMPONENTS=['question','answer','explanation','d1','d2','ok']

def textkey(s):
    return ' '.join(unicodedata.normalize('NFC',s).split()).casefold().rstrip(' .?!؟')

def clean(s,stem=False):
    s=unicodedata.normalize('NFC',s).strip()
    # Only strip transport junk AFTER a question mark, never code or mathematical braces elsewhere.
    if stem:s=re.sub(r'([?؟])\s*[{}\'"\s]+$',r'\1',s)
    return s

def optclean(s):
    return re.sub(r'^\s*[A-C][).:]\s+(?=\S)','',clean(s),count=1)

def base(item,o,lang):
    return {'source':item['texte_source'],'orientation':o,'language':LANG[lang], 'method':P[o][0]}

def pub(d):return {k:d[k] for k in CORE}

def setcore(d,r,item,o):
    for k in CORE:d[k]=clean(r[k],k=='question')
    if o=='concepts':d['contexte']=''
    if o=='comprehension':d['contexte']=item['texte_source']
    d['bonne_reponse']=optclean(d['bonne_reponse'])

def core_problem(d,item,accepted):
    q,a,c,e=(d[k] for k in ('question','bonne_reponse','contexte','explication'))
    if not q or not a or not e:return 'missing question, answer or explanation'
    if len(q)>700 or len(a)>450 or len(e)>2500:return 'unusable text length'
    if len(re.findall(r'(?<!\w)[A-D][).:]\s+',q))>=2:return 'embedded choices in question'
    if re.search(r'[{}\'\"]{2,}\s*$',q):return 'corrupted question suffix'
    if d['orientation']=='concepts' and re.search(r'\b(?:selon (?:le )?passage|given passage|passage given|cette affirmation)\b',q,re.I):return 'question refers to hidden passage; make it autonomous'
    if d['orientation'] not in ('comprehension','algo','grammaire','vocabulaire') and len(textkey(a))>=10 and textkey(a) in textkey(q+' '+c):return 'answer literally exposed in question/context'
    key=exact_key if d['orientation'] in ('algo','grammaire','vocabulaire','calcul') else textkey
    if any(key(q)==key(x['question']) and key(c)==key(x['contexte']) for x in accepted):return 'exact duplicate stem and context'
    return None

def option_problem(d,k):
    x=d.get(k,''); others=[d['bonne_reponse']]
    other='d2' if k=='d1' else 'd1'
    # Check against already present sibling; caller can preserve D1 when D2 is equivalent.
    if d.get(other) and (k=='d2' or d.get('repair_slot')=='d1'):others.append(d[other])
    if not x or len(x)>450:return 'missing or unusable distractor'
    for a in others:
        if exact_key(x)==exact_key(a):return 'identical option'
        if d['orientation'] not in ('algo','grammaire','vocabulaire','calcul') and textkey(x)==textkey(a):return 'same answer wording'
        if d['orientation'] in ('concepts','calcul','analyse','application') and equivalence(x,a)=='EQUIVALENT':return 'proven equivalent option'
        if d['orientation'] in ('concepts','calcul','analyse','application') and same_equation_relation(x,a):return 'same algebraic relation; not a safe distractor'
    if d.get('proof',{}).get('kind')=='numeric':
        p=d['proof']
        try:
            v=numeric_value(x,p['unit'])
            if equal_num(v,p['value']):return 'numerically correct distractor'
            if k=='d2' and d.get('d1') and equal_num(v,numeric_value(d['d1'],p['unit'])):return 'equivalent numeric distractors'
        except (ValueError,TypeError,ArithmeticError):return 'incompatible numeric option'
    return None

def options_payload(d,seed):
    keys=['answer','d1','d2']; random.Random(seed).shuffle(keys)
    values={'answer':d['bonne_reponse'],'d1':d['d1'],'d2':d['d2']}
    return dict(zip('ABC',[values[k] for k in keys])),dict(zip('ABC',keys))

def new_draft(item,o,lang,seed,a,j,accepted):
    d={'orientation':o,'langue':lang,'source_key':item['key'],'references':[{'document_id':item['doc_id'],'page':item.get('page'),'chapitre_id':item.get('chapitre_id'),'item_id':item['item_id'],'extrait':item['texte_source']}], 'proof':{},'mode':'gpu0_author','d1':'','d2':'','cycles':0,'first_audit':True,'feedback':''}
    r=None
    if o=='calcul' and item.get('calculation'):
        r=structured_calculation(item,lang,random.Random(seed));d['proof']=r['proof'];d['reserve']=r.get('reserve',[]);d['mode']='python_proven_calculation'
    elif o=='calcul' and item.get('formule'):
        try:
            r=Builder(a,a,j,{}).infer_calculation(item,lang,random.Random(seed));d['proof']=r['proof'];d['reserve']=r.get('reserve',[]);d['mode']='python_proven_calculation'
        except (ValueError,KeyError,TypeError,ArithmeticError) as e:j.write('proof_unavailable',source=item['key'],reason=str(e))
    elif o=='vocabulaire' and item.get('lexicon'):
        r=lexical_task(item,lang);d['proof']=r['proof'];d['mode']='closed_lexicon'
        helper=Builder(a,a,j,{});helper.glossary=accepted['items'] if isinstance(accepted,dict) else []
        d['reserve']=helper.lexical_reserve(r,item,lang,random.Random(seed))
    if r is None:
        prev=accepted['questions'] if isinstance(accepted,dict) else accepted
        r=a.ask('v3_author_core','Write ONE excellent open question with its correct answer and short explanation from the source. First identify the exact knowledge, then formulate a self-contained question and answer it. No A/B/C options yet. For concepts keep contexte empty (do not show the source). Use exact source for comprehension; code/givens visible when needed. Avoid circular wording or giving away the answer. Return actual answer text, not a letter. Do not add facts unsupported by the course. '+EXPLANATION[o]+' An explanation must state the actual reason, not comment on the wording or generation process.',dict(base(item,o,lang),previous_questions=[x['question'] for x in prev if x['orientation']==o][-10:]),CORE,.4)
    setcore(d,r,item,o)
    return d

def create_options(d,item,worker,j,keys):
    if not keys:return
    o=d['orientation']; lang=d['langue']
    # Deterministically proven candidate reserve where possible. GPU0 still authors ordinary options.
    reserve=d.get('reserve',[])
    for k in keys[:]:
        for r in reserve:
            old=d.get(k,'');d[k]=optclean(r['option'])
            sibling='d2' if k=='d1' else 'd1'
            if not option_problem(d,k) and (not d.get(sibling) or equivalence(d[k],d[sibling])!='EQUIVALENT') and d[k] not in d.get('rejected_options',[]):
                keys.remove(k);break
            d[k]=old
    if keys:
        data=dict(base(item,o,lang),**pub(d), retained={k:d[k] for k in D_FIELDS if k not in keys and d.get(k)}, rejection=d.get('feedback',''), previous_failed=d.get('rejected_options',[])[-8:], distractor_method=P[o][1], common_error_patterns=GENERAL, orientation_error_patterns=orientation_guidance(o), discipline_method=subject_guidance(item,o))
        r=worker.ask('v3_author_options' if worker.gpu==0 else 'v3_repair_options','Provide ONLY the requested wrong options for this exact question. They must be false for these givens, plausible for a student, distinct from the correct answer and retained options. Use the relevant error patterns as suggestions, not mandatory constraints; keep answers natural. Do not repeat the same false meaning in different words. Two simple distractors are sufficient; no need to invent difficult traps. A false option need not be stated verbatim in the course: a logical contradiction is sufficient. For equations, a correct algebraic rearrangement of the answer is NOT an error (e.g. X=Y/Z and Y=X*Z on their common domain). A distractor must answer the exact question. No letter labels or explanations.',data,{k:None for k in keys},.55)
        for k in keys:d[k]=optclean(r[k])

def review(d,item,b,seed):
    o=d['orientation'];lang=d['langue'];base_data=base(item,o,lang)
    options,mapping=options_payload(d,seed)
    if d.get('proof',{}).get('kind')!='numeric':
        r=b.ask('v3_blind','Solve the visible question using the source. Exactly one option should be correct. Return A, B or C only if that option is uniquely correct, multiple if more than one is defensible, none if no correct option, ambiguous if question cannot be answered. Judge each option independently, including correct rearrangements of the same relation written in words or symbols. If two options express the same correct relation for the question, return multiple. Judge logical implications, not only verbatim wording. No expected answer is provided.',dict(base_data,question=d['question'],contexte=d['contexte'],options=options),{'verdict':['A','B','C','multiple','none','ambiguous'],'reason':None},.05)
        expected=next(k for k,v in mapping.items() if v=='answer')
        blind_ok=r['verdict']==expected
        blind={'verdict':r['verdict'],'reason':r['reason'],'mapping':mapping,'expected':expected}
    else:
        # The numeric result and distinctness are checked deterministically. Judge context, not arithmetic.
        blind_ok=True;blind={'verdict':'python_proof','reason':'numeric answer and alternatives checked by Python'}
    data=dict(base_data,**pub(d),d1=d['d1'],d2=d['d2'],independent_result=blind,proof=d.get('proof',{}),prior_feedback=d.get('feedback',''))
    r=b.ask('v3_review','Check this exact QCM. Return one primary component that NEEDS correction or ok. Check autonomous non-circular question and correct orientation; source-grounded answer and explanation; D1 and D2 false, plausible and distinct. A false option may be deduced from the source even if absent verbatim. Accept minor language or style flaws unless they change meaning or the linguistic skill being assessed. French inversion existe-t-il is grammatical. A concise correct paraphrase or formula plus result is sufficient; never require detailed calculation steps. A correct detailed explanation is equally acceptable: return ok when length, detail or style is the only concern. Never request shortening, polishing or restating an already correct explanation. Only flag a missing substantive justification or concrete factual error. Reject explanations about the generation process instead of the course. Do not require perfect distractors; reject only actual ambiguity, correctness, redundancy or obvious irrelevance. The fact that a distractor is false is REQUIRED, not a defect. Accept semantically equivalent correct wording and mathematically equivalent results when conditions and units agree; do not demand verbatim matching. If a distractor is another valid answer in context, repair that distractor, not the valid answer. Check rearranged equations even when expressed in prose: X=Y/Z and Y=X*Z may express the same correct relation. A distractor must answer the exact question, not an unrelated property. Do not excuse a scientifically wrong answer or a second correct option. For semantic duplicates of two wrong choices, identify only one slot to repair. If the blind solution is correct, do not reject the question for cosmetic reasons. If the independent solution disagrees, locate the actual defect; do not approve disagreement. For a Python-proven numeric result, check applicability, conditions, units, explanation and plausibility, not recomputed arithmetic. Give a concrete reason. Verdict question/answer/explanation/d1/d2/ok.',data,{'verdict':COMPONENTS,'reason':None},.05)
    if not blind_ok and r['verdict']=='ok':return 'disagreement','blind and review disagree: '+blind['reason']
    if blind_ok and r['verdict']=='explanation' and style_only_explanation(r['reason']):return 'ok','Explanation explicitly judged correct; stylistic suggestion ignored.'
    return r['verdict'],r['reason']

def style_only_explanation(reason):
    text=' '.join(str(reason).casefold().replace('’',"'").split()).rstrip('.! ')
    return bool(re.fullmatch(r"(?:l'explication(?: fournie)? est correcte mais (?:pourrait|peut) être (?:simplifiée|raccourcie|plus concise)|the explanation is correct but (?:could|can) be (?:shorter|simplified|more concise))",text))

def repair_core(d,item,b,part,reason,accepted):
    if d.get('proof') and part in ('question','answer'):
        # Rebuilding is safer than changing a proved question/answer without recalculating.
        raise Invalid('proved core disputed: '+reason)
    fields=CORE if part=='question' else {'bonne_reponse':None,'explication':None} if part=='answer' else {'explication':None}
    r=b.ask('v3_repair_core','Correct only the requested fields for the identified substantive defect. Preserve other valid fields. If question changes, solve the revised question and explain it using only the course. Do not repeat choices in the stem. '+EXPLANATION[d['orientation']]+' Give the course reason, not a comment about how the text was generated.',dict(base(item,d['orientation'],d['langue']),**pub(d),defect=reason,previous_questions=[x['question'] for x in accepted if x['orientation']==d['orientation']][-10:]),fields,.3)
    if part=='question':
        setcore(d,r,item,d['orientation']);d.pop('core_checked',None)
    else:
        for k,v in r.items():d[k]=optclean(v) if k=='bonne_reponse' else clean(v)
    # Keep candidate options for re-audit in the new context; never trust them automatically.
    d['first_audit']=False

def validate_final(d,seed):
    opts,mapping=options_payload(d,seed);p=[opts[k] for k in 'ABC'];idx=next(i for i,k in enumerate('ABC') if mapping[k]=='answer')
    q={k:v for k,v in d.items() if k in (*CORE,'orientation','langue','source_key','references','proof','mode')}
    q.update(propositions=p,index_bonne_reponse=idx,distractor_metadata=[{'option':d[k],'origin':'author_or_targeted_repair'} for k in D_FIELDS],verification='python_and_gpu1_audit')
    return q

def campaign_identity(kb,cfg):
    immutable={k:cfg[k] for k in ('num','language','allowed','selected','seed')}
    hashes=[hashlib.sha256(Path(__file__).with_name(n).read_bytes()).hexdigest() for n in ('v3.py','engine.py','scientific.py','pedagogy.py')]
    return hashlib.sha256(json.dumps([kb,immutable,hashes],sort_keys=True,ensure_ascii=False).encode()).hexdigest()

def generate_v3(kb,a,b,j,cfg):
    if cfg['num']!=10 or cfg['language'] not in LANG:raise Invalid('E-QUIZ V3: exactly ten questions and valid language required')
    for k in ('round_budget','seconds_budget','core_attempts_per_source'):
        if type(cfg[k]) is not int or cfg[k]<1:raise Invalid('invalid budget '+k)
    order,eligible,quota=plan(kb,cfg['allowed'],cfg['selected'],10,cfg['seed'])
    rng=random.Random(cfg['seed']); items={i['key']:i for i in load_items(kb)}
    for o in order:rng.shuffle(eligible[o])
    path=j.root/'quiz.json';ident=campaign_identity(kb,cfg); start=time.monotonic()
    st={'questions':[],'drafts':{},'tries':{},'rounds':0,'metrics':{},'elapsed_s':0}
    if path.exists():
        old=json.loads(path.read_text());
        if old['identity']!=ident:raise Invalid('campaign identity mismatch; use a new campaign')
        st=old['checkpoint']
    acc=st['questions'];drafts=st['drafts'];tries=st['tries'];m=Counter(st['metrics']);prev_time=st['elapsed_s'];prev_rounds=st['rounds']
    def snap(status='running'):
        st['metrics']=dict(m);st['elapsed_s']=prev_time+time.monotonic()-start
        counts=Counter(q['orientation'] for q in acc)
        complete=len(acc)==10 and counts==quota
        stats={'accepted':len(acc),'requested':10,'completeness':len(acc)/10,'quota':dict(quota),'orientations':dict(counts),'pending_drafts':len(drafts),'work_rounds':st['rounds'],'elapsed_s':st['elapsed_s'],**dict(m),**j.timing(),'human_quality':'not yet independently audited by a human'}
        result={'identity':ident,'requested':10,'questions':acc,'checkpoint':st,'status':status,'complete':complete and status=='success','simulation':cfg.get('simulate',False),'provenance':kb.get('provenance'),'stats':stats}
        atomic(path,result);atomic(j.root/'stats.json',stats);return result
    def next_source():
        counts=Counter(q['orientation'] for q in acc)
        choices=[]
        for o in order:
            if counts[o]>=quota[o]:continue
            used=Counter(q['source_key'] for q in acc if q['orientation']==o)
            for i,it in enumerate(eligible[o]):
                k=o+'|'+it['key'];d=drafts.get(k)
                # Prefer uncovered sources. Existing unfinished cores are never discarded for distractor failure.
                if used[it['key']] and len(eligible[o])>=quota[o] and any(not used[x['key']] and (o+'|'+x['key'] in drafts or tries.get(o+'|'+x['key'],0)<cfg['core_attempts_per_source']) for x in eligible[o]):continue
                if d is None and tries.get(k,0)>=cfg['core_attempts_per_source']:continue
                cycles=d.get('cycles',0) if d else tries.get(k,0)
                stage=0 if d and cycles<=3 else 1 if d is None else 2
                choices.append(((counts[o]/quota[o],bool(used[it['key']]),stage,cycles,i),o,it,k))
        return min(choices,key=lambda x:x[0])[1:] if choices else None
    snap()
    try:
        while len(acc)<10 and st['rounds']-prev_rounds<cfg['round_budget'] and time.monotonic()-start<cfg['seconds_budget']:
            choice=next_source()
            if not choice:break
            o,item,k=choice; st['rounds']+=1;seed=cfg['seed']+st['rounds']*17
            d=drafts.get(k); fresh=d is None
            try:
                if fresh:
                    tries[k]=tries.get(k,0)+1;m['core_attempts']+=1;snap()
                    d=new_draft(item,o,cfg['language'],seed,a,j,{'items':eligible['vocabulaire'],'questions':acc});drafts[k]=d
                    m['gpu0_authored_cores' if d['mode']=='gpu0_author' else 'python_proven_cores']+=1
                    j.write('gpu0_core',**pub(d),source=item['key'],orientation=o,mode=d['mode']);snap()
                    print(f'[{len(acc)}/10] GPU0 noyau : {d["question"]}',flush=True)
                d['cycles']+=1
                # Deterministic early checks, followed by targeted semantic duplicate check only for reused/near-identical stems.
                issue=core_problem(d,item,acc)
                if issue:
                    d['structural_failures']=d.get('structural_failures',0)+1
                    if d['structural_failures']>=4:
                        drafts.pop(k,None);m['invalid_cores']+=1;snap();continue
                    m['core_repairs']+=1;j.write('repairs',source=item['key'],part='question',reason=issue)
                    repair_core(d,item,b,'question',issue,acc);snap();continue
                d['structural_failures']=0
                exp_issue=explanation_problem(d)
                if exp_issue:
                    m['core_repairs']+=1;d['first_audit']=False
                    j.write('repairs',source=item['key'],part='explanation',reason=exp_issue)
                    repair_core(d,item,b,'explanation',exp_issue,acc);snap();continue
                if not d.get('core_checked'):
                    related=[{'question':x['question'],'contexte':x['contexte'],'bonne_reponse':x['bonne_reponse']} for x in acc if x['source_key']==item['key'] or (SequenceMatcher(None,textkey(d['question']),textkey(x['question'])).ratio()>.82 and textkey(d['bonne_reponse'])==textkey(x['bonne_reponse']))]
                    if related:
                        r=b.ask('v3_duplicate','Does this question test exactly the same fact or task as a prior question? Same topic alone is NOT a duplicate. Different numerical givens or different required reasoning are distinct. Return duplicate only for genuinely redundant questions.',dict(base(item,o,cfg['language']),**pub(d),previous=related),{'verdict':['distinct','duplicate'],'reason':None},.05)
                        if r['verdict']=='duplicate':
                            repair_core(d,item,b,'question','duplicate: '+r['reason'],acc);m['core_repairs']+=1;snap();continue
                    d['core_checked']=True;m['structural_cores']+=1;snap()
                bad=[k2 for k2 in D_FIELDS if option_problem(d,k2)]
                if d.get('repair_slot')=='d1' and 'd1' in bad and 'd2' in bad and d.get('d2') and d['d2']!=d['bonne_reponse']:
                    # If D2 was previously valid, check it alone before deciding to replace it.
                    old=d['d1'];d['d1']='';keep=not option_problem(d,'d2');d['d1']=old
                    if keep:bad.remove('d2')
                if bad:
                    for k2 in bad:
                        if d.get(k2):d.setdefault('rejected_options',[]).append(d[k2]);d[k2]=''
                    if d.get('options_attempted'):d['first_audit']=False;m['option_repairs']+=len(bad)
                    worker=a if not d.get('options_attempted') else b
                    create_options(d,item,worker,j,bad);d['options_attempted']=True
                    if worker.gpu==0:j.write('gpu0_options',source=item['key'],d1=d['d1'],d2=d['d2'])
                    snap()
                bad=[k2 for k2 in D_FIELDS if option_problem(d,k2)]
                if d.get('repair_slot')=='d1' and 'd1' in bad and 'd2' in bad and d.get('d2') and d['d2']!=d['bonne_reponse']:
                    # If D2 was previously valid, check it alone before deciding to replace it.
                    old=d['d1'];d['d1']='';keep=not option_problem(d,'d2');d['d1']=old
                    if keep:bad.remove('d2')
                if bad:
                    d['feedback']='; '.join(k2+': '+option_problem(d,k2) for k2 in bad)
                    j.write('repairs',source=item['key'],part='options',reason=d['feedback']);snap();continue
                if not d.get('author_complete_logged'):
                    d['author_complete_logged']=True;m['complete_drafts']+=1;j.write('gpu0_draft',**pub(d),d1=d['d1'],d2=d['d2'],source=item['key'],initial_unrepaired=d['first_audit']);snap()
                verdict,reason=review(d,item,b,seed)
                j.write('audit_v3',source=item['key'],verdict=verdict,reason=reason)
                if verdict=='ok':
                    if d['first_audit']:m['first_pass_accepted']+=1
                    q=validate_final(d,seed);q['id']=f'q{len(acc)+1:02}';acc.append(q);drafts.pop(k);snap();j.write('accepted',**q)
                    print(f'[{len(acc)}/10] VALIDÉ : {q["question"]}',flush=True);continue
                d['first_audit']=False;d['feedback']=reason
                if verdict in D_FIELDS:
                    d.setdefault('rejected_options',[]).append(d[verdict]);d[verdict]='';d['repair_slot']=verdict;m['option_repairs']+=1
                    # Save before calling repair; interruption preserves the other distractor.
                    snap();create_options(d,item,b,j,[verdict]);snap()
                elif verdict in ('question','answer','explanation'):
                    m['core_repairs']+=1;repair_core(d,item,b,verdict,reason,acc);snap()
                else:m['audit_disagreements']+=1;snap()
                print(f'[{len(acc)}/10] GPU1 réparation {verdict} : {reason[:180]}',flush=True)
            except Invalid as e:
                m['invalid_rounds']+=1;j.write('deferred',source=item['key'],reason=str(e));
                if d and str(e).startswith('proved core disputed:'):
                    drafts.pop(k,None) # only a disputed proved core, not a distractor problem
                snap();print(f'[{len(acc)}/10] Brouillon/essai à reprendre : {str(e)[:160]}',flush=True)
        result=snap('success' if len(acc)==10 else 'partial');write_audit(j.root,result);return result
    except BaseException as e:
        snap('interrupted' if isinstance(e,KeyboardInterrupt) else 'error');j.write('errors',error=repr(e));raise

def main(cfg):
    from run import gpu_info
    import subprocess
    kb=select_documents(json.loads(Path(cfg['kb']).read_text()),cfg.get('document_ids'),cfg.get('module_id'))
    if cfg['num']!=10:raise Invalid('fixed ten')
    plan(kb,cfg['allowed'],cfg['selected'],10,cfg['seed'])
    j=Journal(cfg['output']); workers=[]
    if (j.root/'quiz.json').exists():
        old=json.loads((j.root/'quiz.json').read_text());
        if old['identity']!=campaign_identity(kb,cfg):raise Invalid('campaign mismatch')
        if old['complete']:print('Campagne déjà complète.');return 0
    gpus=gpu_info()
    if len(gpus)!=2 or any('T4' not in g[2] for g in gpus):raise RuntimeError('two T4 required')
    try:
        for i,g in enumerate(gpus):workers.append(Local(i,g[1],cfg['model'],cfg['n_ctx'],j,cfg['seed'],cfg['call_timeout']))
        ready=[w.ready() for w in workers]
        apps=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid,gpu_uuid','--format=csv,noheader,nounits'],text=True).splitlines();pairs={tuple(x.strip() for x in row.split(',')) for row in apps}
        if not all((str(w['pid']),w['uuid']) in pairs for w in ready):raise RuntimeError('GPU UUID mapping failed')
        atomic(j.root/'runtime_info.json',{'workers':ready,'gpus':gpu_info(),'model':cfg['model']})
        for w in workers:print('GPU',w.gpu,w.ask('smoke','Return ok.',{}, {'state':['ok']},0.0),flush=True)
        result=generate_v3(kb,*workers,j,cfg);print(json.dumps(result['stats'],ensure_ascii=False,indent=2),flush=True);return 0 if result['complete'] else 2
    finally:
        for w in workers:w.close()
        if (j.root/'quiz.json').exists():write_audit(j.root,json.loads((j.root/'quiz.json').read_text()))

if __name__=='__main__':
    def stop(signum,frame):raise KeyboardInterrupt('stop requested')
    signal.signal(signal.SIGTERM,stop)
    sys.exit(main(json.loads(Path(sys.argv[1]).read_text())))
