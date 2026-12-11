"""E-QUIZ V3 pilot: author GPU0, reviewer/repair GPU1, fixed ten. No network."""
import json, hashlib, random, re, time, unicodedata, signal, sys
from pathlib import Path
from collections import Counter
from difflib import SequenceMatcher
from engine import (Local, Journal, Invalid, WorkerFailure, atomic, plan, select_documents,
                    load_items, structured_calculation, lexical_task, Builder, LANG, PROFILES, write_audit)
from scientific import equivalence, exact_key, numeric_value, equal_num, same_equation_relation
from pedagogy import EXPLANATION, GENERAL, subject_guidance, brief_numeric, explanation_problem, orientation_guidance
from resolution import guidance, evidence_in, numeric_proof, parse_numeric_plan, code_proof, display_numeric, matches, proof_explanation, code_value, explanation_conflict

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
D_FIELDS={'d1':None,'d2':None,'d3':None}
COMPONENTS=['question','answer','explanation',*D_FIELDS,'ok']

def textkey(s):
    return ' '.join(unicodedata.normalize('NFC',s).split()).casefold().rstrip(' .?!؟')

def clean(s,stem=False):
    s=unicodedata.normalize('NFC',s).strip()
    # Only strip transport junk AFTER a question mark, never code or mathematical braces elsewhere.
    if stem:s=re.sub(r'([?؟])\s*[{}\'"\s]+$',r'\1',s)
    return s

def optclean(s):
    return re.sub(r'^\s*[A-D][).:]\s+(?=\S)','',clean(s),count=1)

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
    x=d.get(k,'')
    if not isinstance(x,str) or not x.strip() or len(x)>450:return 'missing or unusable distractor'
    # Compare each pair once, blaming the newly repaired slot rather than a retained one.
    slots=list(D_FIELDS)
    repair=d.get('repair_slot')
    if repair in slots:slots.remove(repair);slots.append(repair)
    others=[d['bonne_reponse']]+[d[t] for t in slots[:slots.index(k)] if d.get(t)]
    for a in others:
        if exact_key(x)==exact_key(a):return 'identical option'
        if d['orientation'] not in ('algo','grammaire','vocabulaire','calcul') and textkey(x)==textkey(a):return 'same answer wording'
        if d['orientation'] in ('concepts','calcul','analyse','application') and equivalence(x,a)=='EQUIVALENT':return 'proven equivalent option'
        if d['orientation'] in ('concepts','calcul','analyse','application') and same_equation_relation(x,a):return 'same algebraic relation; not a safe distractor'
    proof=d.get('proof',{})
    if proof.get('kind')=='numeric':
        try:v=numeric_value(x,proof['unit'])
        except (ValueError,TypeError,ArithmeticError):return 'incompatible numeric option'
        if equal_num(v,proof['value']):return 'numerically correct distractor'
        for a in others[1:]:
            try:
                if equal_num(v,numeric_value(a,proof['unit'])):return 'equivalent numeric distractors'
            except (ValueError,TypeError,ArithmeticError):continue # bad earlier slot is handled separately
    if proof.get('kind')=='code':
        import ast
        try:v=ast.literal_eval(x);expected=ast.literal_eval(proof['value'])
        except (ValueError,TypeError,SyntaxError,RecursionError):return 'expected plain Python literal option'
        if v==expected:return 'same Python result'
        for a in others[1:]:
            try:
                if v==ast.literal_eval(a):return 'equivalent code distractors'
            except (ValueError,TypeError,SyntaxError,RecursionError):continue
    return None

def options_payload(d,seed):
    keys=['answer',*D_FIELDS]; random.Random(seed).shuffle(keys)
    values={'answer':d['bonne_reponse'],**{k:d[k] for k in D_FIELDS}}
    return dict(zip('ABCD',[values[k] for k in keys])),dict(zip('ABCD',keys))

def new_draft(item,o,lang,seed,a,j,accepted):
    d={'orientation':o,'langue':lang,'source_key':item['key'],'references':[{'document_id':item['doc_id'],'page':item.get('page'),'chapitre_id':item.get('chapitre_id'),'item_id':item['item_id'],'extrait':item['texte_source']}], 'proof':{},'mode':'gpu0_author','d1':'','d2':'','d3':'','cycles':0,'first_audit':True,'feedback':''}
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
        r=a.ask('v4_question','Write ONE self-contained open question from the course. Ask only the question, not its answer or explanation. No options. Keep all required givens, conditions and units visible; do not invent facts. For concepts keep context empty, for comprehension use exact source. For analysis ask a deduction, not a direct calculation; for application test selection or interpretation in context. For code tasks show actual complete instructions and inputs. For numerical questions include all data needed for a unique answer. Do not ask for information not derivable from the source.',dict(base(item,o,lang),previous_questions=[x['question'] for x in prev if x['orientation']==o][-10:]),{'question':None,'contexte':None},.4)
        d.update(question=clean(r['question'],True),contexte=clean(r['contexte']),bonne_reponse='',explication='',solved=False,mode='question_first')
        if o=='concepts':d['contexte']=''
        if o=='comprehension':d['contexte']=item['texte_source']
    else:
        setcore(d,r,item,o);d['solved']=True
    return d

SOLVE_FIELDS={'kind':['semantic','numeric','code','insufficient'],'evidence':None,'method':None,'bonne_reponse':None,'explication':None,'execution':None}
def solve_draft(d,item,b,j):
    # No existing answer, explanation, options or audit conclusion is sent to the solver.
    o=d['orientation']; lang=d['langue'];visible=d['question']+'\n'+d['contexte']
    r=b.ask('v4_solve','Solve the fixed open question independently using the source, before seeing options. Select an appropriate method; hints are optional. Give an EXACT contiguous quotation of the source in evidence (not your paraphrase). Verify the applicability conditions and whether the answer is uniquely determined. If not, kind=insufficient. For a numerical calculation in ANY orientation use kind=numeric, execution as plain multiline text: first line expression: m*(vf**2-vi**2)/2; second line unit: J; then one line per given, m = 50 | kg, vf = 6 | m/s, vi = 4 | m/s (use actual newlines, not semicolons); these are format examples only, use actual givens, correct signs and units, do not invent constants. Use dimensionless for unitless results. For a concrete Python result use kind=code and execution as plain minimal Python assignments and final expression, exactly equivalent to visible instructions, no imports or external calls. One final expression or print(value); simple pure functions with one return are supported. A qualitative question about a rule or behavior is semantic, even in scientific or algorithmic subjects. Do not demand execution when no concrete computation is requested. For qualitative questions use kind=semantic and execution=NA. If required data or course rule is missing, do not guess. The answer should be plain result for numeric/code. Explain the actual reason; detail is welcome when useful. Never defend a guessed answer. Do not mention distractors or auditing.',dict(base(item,o,lang),question=d['question'],contexte=d['contexte'],methods=guidance(o)),SOLVE_FIELDS,.08)
    if r['kind']=='insufficient':raise Invalid('unresolved question: insufficient course or givens')
    if not evidence_in(item['texte_source'],r['evidence']):
        # Use actual passage rather than treating a model paraphrase as verified quotation.
        evidence=item['texte_source']; quoted=False
    else:evidence=r['evidence'];quoted=True
    d['resolution']={'kind':r['kind'],'method':r['method'],'evidence':evidence,'exact_quote':quoted}
    ans=optclean(r['bonne_reponse']);exp=clean(r['explication']);proof={}
    if r['kind'] in ('numeric','code'):
        def execute(raw):
            return numeric_proof(parse_numeric_plan(raw),visible,item['texte_source']) if r['kind']=='numeric' else code_proof(raw)
        try:proof=execute(r['execution'])
        except Exception as e:
            # Exactly one format-only repair, preserving the fixed question. No guessed answer fallback.
            j.write('execution_format_failure',source=item['key'],execution_kind=r['kind'],reason=str(e))
            try:
                rr=b.ask('v4_execution_repair','Return ONLY a valid execution plan for the fixed question and course, not an answer. Numeric format: expression: a/b on first line, unit: Pa on second line, then a = 50 | N and b = 10 | m**2 each on separate lines (example only). Code: plain short Python with final expression or print(value). No imports. Use actual givens and applicable source relation; do not invent missing values. If insufficient return NA.',dict(base(item,o,lang),question=d['question'],contexte=d['contexte'],kind=r['kind'],format_error=str(e)[:200]),{'execution':None},.03)
                proof=execute(rr['execution'])
            except Exception as e2:raise Invalid('unresolved question: execution unavailable after targeted retry: '+str(e2)) from e2
        if not matches(proof,ans):
            old=ans;ans=display_numeric(proof) if proof['kind']=='numeric' else proof['value'];exp=proof_explanation(proof,ans,lang)
            j.write('deterministic_correction',source=item['key'],proposed=old,computed=ans,proof=proof)
        # Formula execution is conditional, not a claim of automatic grounding.
    if proof and explanation_conflict(exp):
        exp=proof_explanation(proof,ans,lang)
    d.update(bonne_reponse=ans,explication=exp,proof=proof,solved=True)
    j.write('v4_solution',source=item['key'],resolution=d['resolution'],proof=proof,answer=ans,explanation=exp)


def create_options(d,item,worker,j,keys):
    if not keys:return
    o=d['orientation']; lang=d['langue']
    # Deterministically proven candidate reserve where possible. GPU0 still authors ordinary options.
    reserve=d.get('reserve',[])
    for k in keys[:]:
        for r in reserve:
            old=d.get(k,'');d[k]=optclean(r['option'])
            if not option_problem(d,k) and not any(d.get(t) and (exact_key(d[k])==exact_key(d[t]) or equivalence(d[k],d[t])=='EQUIVALENT') for t in D_FIELDS if t!=k) and d[k] not in d.get('rejected_options',[]):
                keys.remove(k);break
            d[k]=old
    if keys:
        data=dict(base(item,o,lang),**pub(d), retained={k:d[k] for k in D_FIELDS if k not in keys and d.get(k)}, rejection=d.get('feedback',''), previous_failed=d.get('rejected_options',[])[-8:], distractor_method=P[o][1], common_error_patterns=GENERAL, orientation_error_patterns=orientation_guidance(o), discipline_method=subject_guidance(item,o))
        r=worker.ask('v3_author_options' if worker.gpu==0 else 'v3_repair_options','Provide ONLY the requested wrong options for this exact question. They must be false for these givens, plausible for a student, distinct from the correct answer and retained options. Use the relevant error patterns as suggestions, not mandatory constraints; keep answers natural. Do not repeat the same false meaning in different words. The final quiz must contain three distinct wrong options and one correct option; provide exactly the requested slots, not additional traps. A false option need not be stated verbatim in the course: a logical contradiction is sufficient. For equations, a correct algebraic rearrangement of the answer is NOT an error (e.g. X=Y/Z and Y=X*Z on their common domain). A distractor must answer the exact question. For verified numerical or Python-result tasks return only the comparable value (with units when required), or Python literal. No letter labels or explanations.',dict(data,proof=d.get('proof',{})),{k:None for k in keys},.55)
        for k in keys:d[k]=optclean(r[k])

def review(d,item,a,seed):
    # The question author (GPU0), not the solver, audits the finished QCM.
    # No prior corrective verdict is passed, to avoid feedback contamination.
    o=d['orientation']; lang=d['langue']; p=d.get('proof',{})
    if p.get('kind') in ('numeric','code') and p.get('origin') and not matches(p,d['bonne_reponse']):return 'proof_conflict','answer inconsistent with deterministic execution'
    data=dict(base(item,o,lang),**pub(d),**{k:d.get(k,'') for k in D_FIELDS},proof=p,resolution=d.get('resolution',{}))
    r=a.ask('v4_audit','Audit this QCM independently against the actual source and visible question. FIRST check if the question is well-posed, the relevant source law, its assumptions and the mapping of signed givens, units, expression or code to the question. A computed result only proves execution of that formalization; if the formalization does not match the source or question, verdict=question (identify concrete mismatch). Never override correctly executed arithmetic or code with mental calculation. A semantic solution is legitimate WITHOUT numerical or code proof. NEVER treat the absence of arithmetic, code, or numerical data as a defect in a qualitative question. Audit the scientific content directly against the course. For a concrete missing calculation identify the actual erroneous claim or missing necessary data; do not reject merely because no proof exists. Check the answer and explanation for substantive scientific falsehood, contradiction or missing necessary condition. Accept correct paraphrases, detailed explanations, minor imprecision and language flaws without change of meaning. Do NOT repair style, length or merely prefer another formulation. If explanation is correct return ok unless another actual defect exists. Check all three distractors independently: each answers the question, is actually false and not equivalent to another option. Return a single defect and exact concrete reason; evidence must quote source or visible question/explanation showing the defect, or NA if ok. For mathematical/code result protected by proof, do not flag answer unless formalization is wrong (question). No unnecessary changes.',data,{'verdict':COMPONENTS,'reason':None,'evidence':None},.05)
    verdict=r['verdict'];reason=r['reason']
    if verdict=='explanation' and style_only_explanation(reason):return 'ok','Correct explanation; stylistic change ignored.'
    if verdict=='ok':return 'ok',reason
    if verdict=='answer' and p.get('kind') in ('numeric','code','lexicon'):return 'proof_conflict','auditor disputes protected result: '+reason
    if verdict in ('answer','explanation','question') and not any(evidence_in(x,r['evidence']) for x in (item['texte_source'],d['question'],d['contexte'],d['bonne_reponse'],d['explication'],*(d.get(k,'') for k in D_FIELDS))):
        return 'disagreement','audit defect not grounded: '+reason
    return verdict,reason


def style_only_explanation(reason):
    text=' '.join(str(reason).casefold().replace('’',"'").split()).rstrip('.! ')
    return bool(re.fullmatch(r"(?:l'explication(?: fournie)? est correcte mais (?:pourrait|peut) être (?:simplifiée|raccourcie|plus concise)|the explanation is correct but (?:could|can) be (?:shorter|simplified|more concise))",text))

def repair_core(d,item,a,b,part,reason,accepted):
    if part=='question':
        # Never have the repairing model simultaneously generate a new answer.
        if d.get('proof') and not d.get('proof',{}).get('origin'):raise Invalid('proved core disputed: '+reason)
        r=a.ask('v4_question_repair','Correct only the question/context for the concrete defect. No answer, explanation or options. Keep valid givens and source conditions.',dict(base(item,d['orientation'],d['langue']),question=d['question'],contexte=d['contexte'],defect=reason),{'question':None,'contexte':None},.2)
        d.update(question=clean(r['question'],True),contexte=clean(r['contexte']),bonne_reponse='',explication='',proof={},solved=False,d1='',d2='',d3='')
        if d['orientation']=='concepts':d['contexte']=''
        if d['orientation']=='comprehension':d['contexte']=item['texte_source']
        for k in ('core_checked','reserve','resolution','options_attempted','author_complete_logged','repair_slot'):d.pop(k,None)
    elif part=='answer':
        if d.get('proof'):raise Invalid('proved core disputed: '+reason)
        # Independent retry from the fixed question, without the disputed answer or feedback.
        d.update(solved=False,bonne_reponse='',explication='',d1='',d2='',d3='')
        for k in ('core_checked','resolution','reserve','options_attempted','author_complete_logged','repair_slot'):d.pop(k,None)
    elif part=='explanation':
        p=d.get('proof',{})
        if p.get('origin') and p.get('kind') in ('numeric','code'):
            d['explication']=proof_explanation(p,d['bonne_reponse'],d['langue'])
        else:
            r=b.ask('v4_explanation_repair','The answer is fixed. Explain its actual course-based reason; fix only the identified substantive defect. Do not alter the answer, include wrong options, or mention the audit. Detailed correct explanations are allowed.',dict(base(item,d['orientation'],d['langue']),question=d['question'],contexte=d['contexte'],bonne_reponse=d['bonne_reponse'],defect=reason,proof=p),{'explication':None},.08)
            d['explication']=clean(r['explication'])
    d['first_audit']=False


def validate_final(d,seed):
    if any(option_problem(d,k) for k in D_FIELDS):raise Invalid('invalid final distractors')
    opts,mapping=options_payload(d,seed);p=[opts[k] for k in 'ABCD'];idx=next(i for i,k in enumerate('ABCD') if mapping[k]=='answer')
    q={k:v for k,v in d.items() if k in (*CORE,'orientation','langue','source_key','references','proof','mode','resolution')}
    q.update(propositions=p,index_bonne_reponse=idx,distractor_metadata=[{'option':d[k],'origin':'author_or_targeted_repair'} for k in D_FIELDS],verification='v42_independent_resolution_and_audit')
    return q

def campaign_identity(kb,cfg):
    immutable={k:cfg[k] for k in ('num','language','allowed','selected','seed')}
    immutable['history']=cfg.get('history',[])
    immutable['simulate']=cfg.get('simulate',False)
    immutable['model']=cfg.get('model')
    immutable['n_ctx']=cfg.get('n_ctx')
    hashes=[hashlib.sha256(Path(__file__).with_name(n).read_bytes()).hexdigest() for n in ('v4.py','resolution.py','v3.py','engine.py','scientific.py','pedagogy.py')]
    return hashlib.sha256(json.dumps([kb,immutable,hashes],sort_keys=True,ensure_ascii=False).encode()).hexdigest()

def generate_v3(kb,a,b,j,cfg):
    if type(cfg['num']) is not int or cfg['num']!=10 or cfg['language'] not in LANG:raise Invalid('E-QUIZ V3: exactly ten questions and valid language required')
    for k in ('round_budget','seconds_budget','core_attempts_per_source'):
        if type(cfg[k]) is not int or cfg[k]<1:raise Invalid('invalid budget '+k)
    order,eligible,quota=plan(kb,cfg['allowed'],cfg['selected'],10,cfg['seed'])
    history=cfg.get('history',[])
    if not isinstance(history,list) or len(history)>100 or any(not isinstance(q,dict) or not all(isinstance(q.get(k),str) for k in ('question','contexte','source_key','orientation')) for q in history):raise Invalid('invalid history')
    if any(len(q['question'])>700 or len(q['contexte'])>4500 or len(q['source_key'])>512 or q['orientation'] not in PROFILES for q in history):raise Invalid('invalid history entry')
    historical_sources=Counter(q['source_key'] for q in history)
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
        result={'identity':ident,'requested':10,'questions':acc,'checkpoint':st,'status':status,'complete':complete and status=='success','simulation':cfg.get('simulate',False),'option_count':4,'provenance':kb.get('provenance'),'stats':stats}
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
                choices.append(((counts[o]/quota[o],bool(used[it['key']]),stage,historical_sources[it['key']],cycles,i),o,it,k))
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
                    d=new_draft(item,o,cfg['language'],seed,a,j,{'items':eligible['vocabulaire'],'questions':history+acc});drafts[k]=d
                    m['gpu0_authored_questions' if d['mode']=='question_first' else 'structured_authoring']+=1
                    if d.get('proof',{}).get('kind')=='numeric':m['python_proven_cores']+=1
                    j.write('v4_question',question=d['question'],contexte=d['contexte'],source=item['key'],orientation=o,mode=d['mode']);snap()
                    print(f'[{len(acc)}/10] Question : {d["question"]}',flush=True)
                d['cycles']+=1
                if d['cycles']>8:
                    drafts.pop(k,None);m['invalid_cores']+=1;snap();continue
                if not d.get('solved'):
                    solve_draft(d,item,b,j);m['independent_solutions']+=1
                    if d.get('proof'):m['transversal_executions']+=1
                    snap()
                # Deterministic early checks, followed by targeted semantic duplicate check only for reused/near-identical stems.
                issue=core_problem(d,item,history+acc)
                if issue:
                    d['structural_failures']=d.get('structural_failures',0)+1
                    if d['structural_failures']>=4:
                        drafts.pop(k,None);m['invalid_cores']+=1;snap();continue
                    m['core_repairs']+=1;j.write('repairs',source=item['key'],part='question',reason=issue)
                    repair_core(d,item,a,b,'question',issue,acc);snap();continue
                d['structural_failures']=0
                exp_issue=explanation_problem(d) or explanation_conflict(d['explication'])
                if exp_issue:
                    m['core_repairs']+=1;d['first_audit']=False
                    j.write('repairs',source=item['key'],part='explanation',reason=exp_issue)
                    repair_core(d,item,a,b,'explanation',exp_issue,acc);snap();continue
                if not d.get('core_checked'):
                    related=[{'question':x['question'],'contexte':x['contexte'],'bonne_reponse':x.get('bonne_reponse','')} for x in history+acc if x['source_key']==item['key'] or (SequenceMatcher(None,textkey(d['question']),textkey(x['question'])).ratio()>.82 and textkey(d['bonne_reponse'])==textkey(x.get('bonne_reponse','')))][-10:]
                    if related:
                        r=b.ask('v3_duplicate','Does this question test exactly the same fact or task as a prior question? Same topic alone is NOT a duplicate. Different numerical givens or different required reasoning are distinct. Return duplicate only for genuinely redundant questions.',dict(base(item,o,cfg['language']),**pub(d),previous=related),{'verdict':['distinct','duplicate'],'reason':None},.05)
                        if r['verdict']=='duplicate':
                            repair_core(d,item,a,b,'question','duplicate: '+r['reason'],acc);m['core_repairs']+=1;snap();continue
                    d['core_checked']=True;m['structural_cores']+=1;snap()
                bad=[k2 for k2 in D_FIELDS if option_problem(d,k2)]
                if bad:
                    for k2 in bad:
                        if d.get(k2):d.setdefault('rejected_options',[]).append(d[k2]);d[k2]=''
                    if d.get('options_attempted'):d['first_audit']=False;m['option_repairs']+=len(bad)
                    worker=a if not d.get('options_attempted') else b
                    create_options(d,item,worker,j,bad);d['options_attempted']=True
                    if worker.gpu==0:j.write('gpu0_options',source=item['key'],**{k:d[k] for k in D_FIELDS})
                    snap()
                bad=[k2 for k2 in D_FIELDS if option_problem(d,k2)]
                if bad:
                    d['feedback']='; '.join(k2+': '+option_problem(d,k2) for k2 in bad)
                    j.write('repairs',source=item['key'],part='options',reason=d['feedback']);snap();continue
                if not d.get('author_complete_logged'):
                    d['author_complete_logged']=True;m['complete_drafts']+=1;j.write('gpu0_draft',**pub(d),**{k:d[k] for k in D_FIELDS},source=item['key'],initial_unrepaired=d['first_audit']);snap()
                verdict,reason=review(d,item,a,seed)
                j.write('audit_v4',source=item['key'],verdict=verdict,reason=reason)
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
                    m['core_repairs']+=1;repair_core(d,item,a,b,verdict,reason,acc);snap()
                elif verdict in ('proof_conflict','disagreement'):
                    m['audit_disagreements']+=1
                    d['audit_conflicts']=d.get('audit_conflicts',0)+1
                    # Do not overwrite a computed answer on unsupported criticism. Retire unresolved candidate after two audits.
                    if d['audit_conflicts']>=2:
                        drafts.pop(k,None);m['invalid_cores']+=1
                    snap()
                else:m['audit_disagreements']+=1;snap()
                print(f'[{len(acc)}/10] Audit / réparation {verdict} : {reason[:180]}',flush=True)
            except Invalid as e:
                m['invalid_rounds']+=1;j.write('deferred',source=item['key'],reason=str(e));
                if d and str(e).startswith(('proved core disputed:','unresolved question:')):
                    drafts.pop(k,None) # only a disputed proved core, not a distractor problem
                snap();print(f'[{len(acc)}/10] Brouillon/essai à reprendre : {str(e)[:160]}',flush=True)
        result=snap('success' if len(acc)==10 else 'partial');write_audit(j.root,result);return result
    except BaseException as e:
        snap('interrupted' if isinstance(e,KeyboardInterrupt) else 'error');j.write('errors',error=repr(e));raise

def main(cfg):
    from run import gpu_info
    import subprocess
    kb=select_documents(json.loads(Path(cfg['kb']).read_text()),cfg.get('document_ids'),cfg.get('module_id'))
    if type(cfg['num']) is not int or cfg['num']!=10:raise Invalid('fixed ten')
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
