"""Bounded, synthetic qualification of complementary models; no auto-approval."""
import argparse,json,sys
from pathlib import Path
from collections import Counter
from datetime import datetime, timezone
import httpx
from adaptive import MODELS, allowed_provider
from qualify import qualify

# Priorities are hypotheses, NOT measurements. Each case tests exactly one scope.
PLAN = [
 ('oss20','author','concepts','fr'),
 ('nemotron','judge','calcul','fr'),
 ('router-deepseek-r1','judge','calcul','fr'),
 ('gemini','author','comprehension','en'),
 ('nim-deepseek-pro','judge','calcul','fr'),
 ('nim-deepseek-flash','author','analyse','fr'),
 ('nim-kimi','author','algo','en'),
 ('nim-glm','judge','algo','en'),
 ('gemma26','author','vocabulaire','ar'),
 ('gemma31','judge','grammaire','fr'),
 ('router-deepseek-v3','author','application','fr'),
 ('nim-qwen','author','concepts','ar'),
 ('cf-gemma26','author','vocabulaire','ar'),
 ('cf-glm','judge','algo','en'),
 ('cf-nemotron','judge','analyse','fr'),
]

def free_ids(rows):
    result=set()
    for row in rows:
        if not isinstance(row,dict):continue
        model=row.get('id','');p=row.get('pricing',{})
        if not isinstance(model,str) or not model.endswith(':free') or not isinstance(p,dict):continue
        try:
            if all(k in p and float(p[k])==0 for k in ('prompt','completion')):result.add(model)
        except (TypeError,ValueError):pass
    return result

def router_catalog():
    with httpx.Client(timeout=15,follow_redirects=False) as c:
        r=c.get('https://openrouter.ai/api/v1/models');r.raise_for_status()
        return free_ids(r.json()['data'])

def run(plan,limit,per_provider,report,qualifier=qualify,catalog=router_catalog):
    counts=Counter();blocked=set();router_ids=None;router_error=False;tested=0;results=[]
    for alias,role,orientation,lang in plan:
        m=MODELS[alias];base=dict(model=alias,role=role,orientation=orientation,lang=lang)
        if not allowed_provider(m):r=dict(base,status='SKIPPED_FREE_ACCOUNT_OR_KEY')
        elif m.provider in blocked:r=dict(base,status='SKIPPED_PROVIDER_BLOCKED')
        elif tested>=limit or counts[m.provider]>=per_provider:r=dict(base,status='SKIPPED_BUDGET')
        else:
            if m.provider=='router' and router_ids is None and not router_error:
                try:router_ids=catalog()
                except Exception:router_error=True
            if m.provider=='router' and (router_error or m.model not in (router_ids or set())):r=dict(base,status='SKIPPED_FREE_CATALOG_UNCONFIRMED')
            else:
                counts[m.provider]+=1;tested+=1;r=qualifier(alias,role,orientation,lang)
                if r.get('status')=='API_ERROR' and r.get('http') in (401,402,403,429):blocked.add(m.provider)
        results.append(r);print(json.dumps(r,ensure_ascii=True),flush=True)
        # Save progress after every result (synthetic content only, no API keys).
        report.write_text(json.dumps({'tested_cases':tested,'results':results},ensure_ascii=True,indent=2),encoding='utf8')
    return results

def main():
    p=argparse.ArgumentParser();p.add_argument('--max-cases',type=int,default=6,choices=range(1,16));p.add_argument('--per-provider',type=int,default=2,choices=range(1,6));p.add_argument('--provider',nargs='+',choices=['groq','google','router','nvidia','cloudflare']);p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    plan=[x for x in PLAN if not a.provider or MODELS[x[0]].provider in a.provider]
    run(plan,a.max_cases,a.per_provider,a.report)
    print('QUALIFICATION_REPORT_READY | no model automatically approved',flush=True)
if __name__=='__main__':main()
