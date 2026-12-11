"""Compact direct batch pipeline, based on documented concept-based workflows.
Uses a MIT-licensed concept allocation port from Quizard 0.1.0. Retains the existing E-QUIZ wire contract.
"""
import random
import re
from collections import Counter
from simple import (DRAFT, SOLVE, Rejected, Invalid, audit, data, visible, check_draft,
                    EXECUTION, AUTHOR_RULES, canonical, plan, enrich_pools, source_priority)
from contract3 import convert
from quizard_concepts import ConceptPlanner

BATCH = 3
MAX_CANDIDATES = 40

class Capture(Exception):
    pass

class CaptureWorker:
    def ask(self,task,instruction,payload,fields,temp):
        self.spec=(instruction,payload,fields)
        raise Capture

class ReplayWorker:
    def __init__(self, value):self.value=value
    def ask(self,*args):return self.value


STAGE_INSTRUCTIONS = {
    'questions': 'For each q slot write one autonomous question (question) and only necessary givens or reading passage (contexte; may be empty). Match orientation and language. Use the exact source, not its title as proof. No answer or hints in the question/context. If insufficient return question=NA. Use $...$ for formulas. Return one flat object with the listed prefixed keys.',
    'solutions': 'Solve each fixed question from its source without a proposed key. Give bonne_reponse and two concise plausible FALSE alternatives d1,d2. Move common premises to the question; no equivalent or merely weaker true alternatives. Respect all assumptions. Use $...$ for math. execution_kind=none/numeric/python; execution=NA if none. Numeric: expression: F/S, unit: Pa, F = 50 | N, S = 10 | m**2 (each on own line; actual givens and law only). Python: exact visible bounded code. If infeasible use none. Return flat prefixed keys.',
    'reviews': 'Independently solve each fixed question from the selected source. Judge EACH option against the full question, including hypotheses, equivalence, implications and counterexamples. analyse_options: A=V; B=F; C=F (V correct,F incorrect,U uncertain). reponses_correctes: array of ALL true letters. pedagogie=ok ONLY if exactly one true option, both false choices distinct and plausible, requested orientation/language match, source supports answer, no answer leakage and clear notation. Otherwise reject. explication: concise justification of the correct answer in requested language, math in $...$. Return flat prefixed keys.'
}

def batch_ask(pool, role, lang, candidates, specs, stage):
    from compact_transport import ask
    compact=[]
    for instruction,item,fs in specs:
        # Original exact evidence is never shortened. Drop duplicated whole-page text.
        row={k:v for k,v in item.items() if k in ('source','notion','orientation','language','question','contexte','options','relation_hints','avoid_questions')}
        if 'avoid_questions' in row:row['avoid_questions']=row['avoid_questions'][:4]
        if stage=='questions':
            row['skill']={'concepts':'recall concepts/properties/hypotheses','calcul':'calculate from quantities and a source rule','analyse':'reason, compare or infer','application':'apply rule to a specific case','algo':'trace or reason about an algorithm','grammaire':'apply a grammar rule','vocabulaire':'meaning or translation','comprehension':'interpret a supplied reading passage'}[row['orientation']]
        compact.append((instruction,row,fs))
    return ask(pool,role,lang,candidates,compact,stage,STAGE_INSTRUCTIONS[stage])

def redundant_options(opts):
    # Conservative signal: a long identical prefix across all three options.
    words=[re.findall(r'\w+|[^\w\s]',canonical(x)) for x in opts]
    prefix=0
    for triple in zip(*words):
        if len(set(triple))!=1:break
        prefix+=1
    return prefix>=8 and prefix>=0.5*min(map(len,words))


def produce_group(pool,lang,group,seed,journal):
    common=AUTHOR_RULES+' Use math delimiters $...$ or \\( ... \\). Move shared premises into the stem, not every choice. Avoid answer leakage. '
    qs=batch_ask(pool,'author',lang,group,[(common+' Write a meaningful, autonomous question and essential context only, without any proposed answer. If insufficient use NA.',dict(data(c,lang),avoid_questions=c.get('avoid',[])),DRAFT) for c in group],'questions')
    good=[]
    for c,q in zip(group,qs):
        if q is not None and q['question'].strip().upper()!='NA':c['draft']=q;good.append(c)
    if not good:return []
    sols=batch_ask(pool,'author',lang,good,[(common+' Solve the fixed question independently of any proposed answer. Supply one true answer and two distinct plausible false choices; no equivalent true alternatives. '+EXECUTION,dict(data(c,lang),**c['draft']),SOLVE) for c in good],'solutions')
    checks=[];specs=[]
    for c,sol in zip(good,sols):
        if sol is None:continue
        c['draft'].update(sol)
        try:
            opts=check_draft(c)
            if redundant_options(opts):raise Rejected('repeated premises across choices')
            w=CaptureWorker()
            try:audit(c,lang,w,journal,seed)
            except Capture:pass
            checks.append(c)
            instruction,payload,fields=w.spec
            specs.append((instruction+' Reject all equivalent characterizations, true but weaker alternatives, and repeated premises that obscure the distinction. Explicitly test each option under the same assumptions.',payload,fields))
        except (Rejected,Invalid,ValueError) as exc:
            journal.write('rejections',reason=str(exc));continue
    if not checks:return []
    verdicts=batch_ask(pool,'judge',lang,checks,specs,'reviews')
    accepted=[]
    for c,v in zip(checks,verdicts):
        if v is None:continue
        try:
            q=audit(c,lang,ReplayWorker(v),journal,seed)
            if c['_models_author'] & c['_models_judge']:raise Rejected('model independence')
            accepted.append((c,q))
        except (Rejected,Invalid,ValueError) as exc:
            journal.write('rejections',reason=str(exc));continue
    return accepted


def run_batch(body,pool,journal,simulation=False):
    kb,selected,lang,seed=(body[k] for k in ('kb','selected','language','seed'))
    if kb.get('provenance')!='equiz-course-knowledge' or lang not in ('fr','en','ar') or len(set(selected))!=len(selected):raise Invalid('request contract')
    if any(d.get('module_id')!=kb.get('module_id') for d in kb['documents']):raise Invalid('cross-module snapshot')
    order,pools,quota=plan(kb,selected,selected,10,seed)
    enrich_pools(kb,pools)
    rng=random.Random(seed);history=body.get('history',[])
    seen={canonical(visible(q)) for q in history};accepted=[];counts=Counter();used=Counter();attempted=Counter();serial=0
    for o in order:rng.shuffle(pools[o])
    planner=ConceptPlanner(pools,quota)
    from api_transport import APIError
    stop=None
    while len(accepted)<10 and serial<MAX_CANDIDATES:
        group=[];reserved=Counter()
        for _ in range(min(BATCH,10-len(accepted),MAX_CANDIDATES-serial)):
            eligible=[o for o in order if counts[o]+reserved[o]<quota[o]]
            if not eligible:break
            o=min(eligible,key=lambda x:(counts[x]+reserved[x],order.index(x)))
            item=planner.pick(o,attempted,used,source_priority)
            attempted[o,item['key']]+=1;used[item['key']]+=1;reserved[o]+=1;serial+=1
            group.append(dict(id=serial,item=item,orientation=o,repair=0,language=lang,hybrid=True,avoid=[visible(q)[:160] for q in history[:2]]+[visible(q)[:160] for q in accepted[-2:]]))
        try:rows=produce_group(pool,lang,group,seed,journal)
        except APIError as exc:
            stop=exc.reason+':'+str(exc.status);break
        except Invalid:
            journal.write('rejections',reason='batch invalid JSON')
            # Discard malformed batch; subsequent attempts use new candidates. No repair loop.
            continue
        for c,q in rows:
            key=canonical(visible(q))
            if key in seen:
                journal.write('rejections',reason='duplicate question');continue
            seen.add(key);accepted.append(q);counts[c['orientation']]+=1;journal.write('accepted',**q)
        if getattr(pool,'compact_stop',None):
            exc=pool.compact_stop;stop=exc.reason+':'+str(exc.status);break
    if not stop and not accepted and getattr(journal,'events',{}).get('transport:unusable_single',0) and not any(k.endswith(':ok') for k in journal.events):
        stop='API_REQUEST_TOO_LARGE:413'
    complete=len(accepted)==10 and counts==quota
    rng.shuffle(accepted)
    result=dict(complete=complete,simulation=simulation,status='success' if complete else 'partial',option_count=3,questions=accepted,stats={'stop':'complete' if complete else (stop or 'source_sweep_no_progress'),'candidates':serial,'accepted':len(accepted),'counts':dict(counts),'quota':dict(quota)})
    if complete and not simulation:convert(result,kb,selected,lang,[visible(q) for q in history])
    return result
