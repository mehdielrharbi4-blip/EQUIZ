"""Read-only catalogue and opt-in synthetic inference probe; never prints keys or bodies."""
import argparse
import json
import os
from pathlib import Path
import re
import time
import httpx
from fast_transport import transport_config, http_options, TransportConfigurationError

KEYS = {'EQUIZ_FREELLMAPI_KEY','EQUIZ_FREE_ONLY_FREELLMAPI','EQUIZ_LOGIC_API_ALLOW_COURSE',
        'EQUIZ_FAST_GATEWAY_URL','EQUIZ_FAST_TAILSCALE_HOST','EQUIZ_FAST_AUTHOR_MODEL','EQUIZ_FAST_JUDGE_MODEL'}


def read_env_file(path):
    result = {}
    for line in Path(path).read_text(encoding='utf-8-sig').splitlines():
        line=line.strip()
        if not line or line.startswith('#') or '=' not in line:continue
        k,v=line.split('=',1)
        k=k.strip();v=v.strip()
        if k not in KEYS:continue
        if len(v)>=2 and v[0]==v[-1] and v[0] in ('"',"'"):v=v[1:-1]
        if k in result:raise ValueError('duplicate_setting')
        result[k]=v
    return result


def probe(client, base, models, inference=False):
    report={'catalog_http':None,'catalog_count':0,'requested_models_present':{},'inference_requested':inference,
            'inference':[],'routes_distinct':False,'ok':False}
    r=client.get(base+'/models',timeout=20)
    report['catalog_http']=r.status_code
    if not r.is_success:return report
    catalog=r.json().get('data',[])
    ids={row.get('id') for row in catalog if isinstance(row,dict) and isinstance(row.get('id'),str)}
    report['catalog_count']=len(ids)
    report['requested_models_present']={m:m in ids for m in models}
    if not all(m in ids for m in models):return report
    if not inference:
        report['ok']=True;return report
    routes=[]
    for model in models:
        t=time.monotonic()
        r=client.post(base+'/chat/completions',json={'model':model,'stream':False,'temperature':0,'max_tokens':100,
             'messages':[{'role':'user','content':'Test technique sans document : réponds uniquement par le nombre 4 à la question 2+2.'}]},timeout=45)
        entry={'model':model,'http':r.status_code,'seconds':round(time.monotonic()-t,2),'route_verified':False,'answer_ok':False}
        report['inference'].append(entry)
        if not r.is_success:
            # No retry or second call on quota or failure; do not print provider messages.
            if r.status_code==429:entry['quota_wait']=True
            return report
        route=r.headers.get('x-routed-via','')
        entry['route_verified']=bool(re.fullmatch(r'[\w./:@-]{3,150}',route,re.ASCII) and '/' in route)
        routes.append(route.rsplit('/',1)[-1].lower() if entry['route_verified'] else '')
        content=r.json()['choices'][0]['message']['content']
        entry['answer_ok']=isinstance(content,str) and content.strip()=='4'
    report['routes_distinct']=bool(all(routes) and routes[0]!=routes[1])
    report['ok']=report['routes_distinct'] and all(x['answer_ok'] for x in report['inference'])
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--env-file',help='Local confidential dotenv file; never exported')
    p.add_argument('--local',action='store_true',help='Force the exact local desktop URL')
    p.add_argument('--inference',action='store_true',help='Two tiny real inference calls; only after checking free routes')
    args=p.parse_args()
    try:
        env={k:v for k,v in os.environ.items() if k in KEYS}
        if args.env_file:env.update(read_env_file(args.env_file))
        if args.local:env['EQUIZ_FAST_GATEWAY_URL']='http://127.0.0.1:31415/v1'
        base,proxy=transport_config(env)
        key=env.get('EQUIZ_FREELLMAPI_KEY')
        if not key or env.get('EQUIZ_FREE_ONLY_FREELLMAPI')!='1':raise ValueError('configuration')
        models=[env.get('EQUIZ_FAST_AUTHOR_MODEL','gemma-4-26b-a4b-it'),env.get('EQUIZ_FAST_JUDGE_MODEL','gpt-oss-120b')]
        if any(not re.fullmatch(r'[\w./:@-]{1,150}',m,re.ASCII) for m in models):raise ValueError('model_id')
        with httpx.Client(headers={'Authorization':'Bearer '+key},**http_options(proxy)) as client:
            result=probe(client,base,models,args.inference)
    except (ValueError,OSError,httpx.HTTPError,KeyError,TypeError,IndexError,AttributeError,TransportConfigurationError) as exc:
        result={'ok':False,'error_category':type(exc).__name__}
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 0 if result['ok'] else 1

if __name__=='__main__':raise SystemExit(main())
