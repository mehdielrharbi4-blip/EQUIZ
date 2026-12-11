import argparse,json,time,hashlib,csv,sys
from pathlib import Path
from types import SimpleNamespace
from simple import run,visible,AUDIT,audit_defect
from context_quality import AUDIT_RULES
from engine import Journal,Local,atomic
from gpu import GPU,devices,verify_mapping,make_gpu
from context_quality import attach_pages
from v4 import generate_v3
from v42_contract import snapshot,convert as convert4,ORIENTATION,REVERSE
from contract3 import convert as convert3

def load_export(path,orientations):
    x=json.loads(Path(path).read_text(encoding='utf8'))
    if x['state']!='READY':raise ValueError('export not READY')
    d=SimpleNamespace(pk=x['document_id'],pages=x['extracted_pages'],empreinte=x['fingerprint'],chapitre_id='offline-chapter')
    selected=[REVERSE.get(o,o) for o in orientations]
    kb,selected=snapshot([d],{str(d.pk):x['groq_analysis']},'offline-module',list(ORIENTATION),selected,x['analyzer_version'])
    return attach_pages(kb,x),selected

def main():
    p=argparse.ArgumentParser();p.add_argument('--export',required=True);p.add_argument('--author',required=True);p.add_argument('--judge');p.add_argument('--out',required=True);p.add_argument('--orientations',nargs='+',default=['concepts']);p.add_argument('--language',choices=['fr','en','ar'],default='fr');p.add_argument('--runs',type=int,default=2);p.add_argument('--seed',type=int,default=104729);p.add_argument('--mode',choices=['simple','baseline','both'],default='simple');p.add_argument('--reference-model');p.add_argument('--context',type=int,default=8192);p.add_argument('--timeout',type=int,default=120);p.add_argument('--author-chat');p.add_argument('--judge-chat');a=p.parse_args()
    if a.runs<1:raise ValueError('runs >=1')
    kb,selected=load_export(a.export,a.orientations);root=Path(a.out);root.mkdir(parents=True,exist_ok=False)
    summary=[];auditrows=[];modes=['baseline','simple'] if a.mode=='both' else [a.mode]
    for mode in modes:
        history=[];workers=[];rows=devices();setup=Journal(root/mode/'setup');loadstart=time.monotonic()
        try:
            for g,row in enumerate(rows):
                if mode=='baseline':workers.append(Local(g,row[0],a.reference_model or a.author,a.context,setup,a.seed,a.timeout))
                else:workers.append(make_gpu(g,row[0],a.author if g==0 else a.judge or a.author,setup,a.seed,a.timeout,a.context,a.author_chat if g==0 else a.judge_chat))
            ready=[w.ready() for w in workers];pids=[r['pid'] if isinstance(r,dict) else r for r in ready];verify_mapping(workers,pids,rows)
            for w in workers:w.ask('smoke','Return ok.',{},{'state':['ok']},0)
            if mode=='simple' and hasattr(workers[1],'url'):
                # Small known-answer diagnostics, outside the measured generation time.
                cases=[('Quelle est la valeur de 2+3 ?', 'Deux plus trois vaut cinq.', {'A':'4','B':'5','C':'6'}, ['B']),
                       ('Quelle affirmation est vraie pour tout réel x ?', 'Le carré d’un réel est positif ou nul.', {'A':'x² ≥ 0','B':'x² ≥ -1','C':'x² < 0'}, ['A','B']),
                       ('Quelle condition caractérise une fonction mesurable réelle intégrable ?', 'Une fonction réelle mesurable est intégrable si et seulement si l’intégrale de |f| est finie. |f| = f⁺ + f⁻.', {'A':'L’intégrale de |f| est finie.','B':'Les intégrales de f⁺ et f⁻ sont toutes deux finies.','C':'La fonction est continue.'}, ['A','B'])]
                checks=[]
                for q,source,opts,key in cases:
                    r=workers[1].ask('judge_preflight',AUDIT_RULES,dict(source=source,course_context=source,language='French',orientation='concepts',question=q,contexte='',options=opts),AUDIT,.05)
                    checks.append(dict(question=q,expected=key,verdict=r,passed=set(r.get('reponses_correctes',[]))==set(key)))
                atomic(setup.root/'judge_preflight.json',checks);print('JUDGE PREFLIGHT',sum(x['passed'] for x in checks),'/',len(checks),'diagnostic only',flush=True)
            load=time.monotonic()-loadstart;print('MODELS READY',mode,round(load,2),flush=True)
            for n in range(a.runs):
                j=Journal(root/mode/f'run_{n+1:02}');seed=a.seed+7919*n
                for w in workers:w.journal=j;w.seed=seed;w.count=0
                body=dict(kb=kb,selected=selected,language=a.language,seed=seed,history=history.copy());start=time.monotonic();error=None
                try:
                    if mode=='baseline':
                        result=generate_v3(kb,*workers,j,dict(num=10,language=a.language,allowed=selected,selected=selected,seed=seed,history=history.copy(),simulate=False,model=a.reference_model or a.author,n_ctx=a.context,round_budget=100,seconds_budget=1800,core_attempts_per_source=4))
                    else:result=run(body,*workers,j)
                except Exception as e:
                    error=repr(e);result=dict(complete=False,status='error',simulation=False,option_count=3 if mode=='simple' else 4,questions=[])
                    print('ERROR',error,flush=True)
                elapsed=time.monotonic()-start;ok=False
                if result.get('complete'):
                    try:(convert3 if mode=='simple' else convert4)(result,kb,selected,a.language,[visible(q) for q in history]);ok=True
                    except ValueError as e:error=str(e)
                atomic(j.root/'result.json',result);qs=result['questions']
                row=dict(mode=mode,seed=seed,seconds=elapsed,time_within_250_s=elapsed<=250,load_s=load,accepted=len(qs),contract=ok,error=error,shared_sources=len({q['source_key'] for q in qs}&{q['source_key'] for q in history}),timing=j.timing(),stats=result.get('stats',{}));summary.append(row)
                for idx,q in enumerate(qs):auditrows.append([mode,n+1,idx+1,visible(q),*(q['propositions']+['']*(4-len(q['propositions']))),q['references'][0]['extrait'],q['explication'],q['index_bonne_reponse']+1,'','',''])
                if ok:history.extend(qs)
                atomic(root/'summary.json',dict(export_sha256=hashlib.sha256(Path(a.export).read_bytes()).hexdigest(),author=a.author,judge=a.judge or a.author,reference_model=a.reference_model or a.author,orientation=selected,language=a.language,runs=summary,human_quality='not audited',target_s=200,maximum_acceptable_s=250,candidate='simple_3_logic'))
                with (root/'audit_humain.csv').open('w',encoding='utf-8-sig',newline='') as f:
                    cw=csv.writer(f);cw.writerow(['mode','quiz','q','question','A','B','C','D','source','explanation','engine_key_1based','human_key','pedagogy','notes']);cw.writerows(auditrows)
                print('RESULT',mode,n+1,f'{len(qs)}/10',round(elapsed,2),'contract',ok,flush=True)
                if not all(w.p.is_alive() if hasattr(w.p,'is_alive') else w.p.poll() is None for w in workers):break
        finally:
            for w in workers:w.close()
if __name__=='__main__':main()
