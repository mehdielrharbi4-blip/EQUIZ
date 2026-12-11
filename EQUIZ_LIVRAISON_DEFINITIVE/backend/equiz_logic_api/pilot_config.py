"""Prepare local pilot configuration from live catalogues, not a quality certification."""
import argparse,json,os,sys
from pathlib import Path
import httpx
from adaptive import MODELS,ORIENTATIONS,LANGUAGES,allowed_provider
from qualify_priority import free_ids

URLS={
 'groq':'https://api.groq.com/openai/v1/models',
 'google':'https://generativelanguage.googleapis.com/v1beta/models?pageSize=100',
 'router':'https://openrouter.ai/api/v1/models',
 'nvidia':'https://integrate.api.nvidia.com/v1/models',
}
def catalogue(provider,client):
    models=[m for m in MODELS.values() if m.provider==provider]
    if not models or not allowed_provider(models[0]):return set(),'NO_FREE_ACCOUNT_OR_KEY'
    if provider not in URLS:return set(),'MANUAL_FREE_CATALOG_REQUIRED'
    headers={}
    if provider=='google':headers={'x-goog-api-key':os.environ[models[0].keyvar]}
    elif provider!='router':headers={'Authorization':'Bearer '+os.environ[models[0].keyvar]}
    try:
        r=client.get(URLS[provider],headers=headers,timeout=20)
        if r.status_code!=200:return set(),'HTTP_'+str(r.status_code)
        d=r.json()
        if provider=='router':ids=free_ids(d['data'])
        elif provider=='google':
            ids={x['name'].removeprefix('models/') for x in d['models'] if 'generateContent' in x.get('supportedGenerationMethods',[])}
        else:ids={x['id'] for x in d['data']}
        return ids,'OK'
    except (httpx.HTTPError,ValueError,KeyError,TypeError):return set(),'CATALOG_UNAVAILABLE'

# All enabled models are candidates in a LOCAL PILOT, not certified
# for all orientations. Each question still goes through the unchanged
# independent audit, deterministic check, and one-correction contract.
AUTHOR_ORDER=('qwen','oss20','oss120','gemma26','router-gemma26','gemini','gemma31','router-gemma31',
              'router-nano','nemotron','router-lightning','nim-deepseek-flash','nim-deepseek-pro',
              'nim-qwen','nim-kimi','nim-glm','router-deepseek-r1','router-deepseek-v3',
              'cf-gemma26','cf-glm','cf-nemotron')
JUDGE_ORDER=('oss120','nemotron','qwen','oss20','router-nano','gemma31','router-gemma31',
             'gemma26','router-gemma26','gemini','nim-deepseek-pro','nim-deepseek-flash',
             'nim-kimi','nim-glm','nim-qwen','router-deepseek-r1','router-deepseek-v3',
             'router-lightning','cf-gemma26','cf-glm','cf-nemotron')
def prepare(client):
    enabled=set();report={}
    for provider in ('groq','google','router','nvidia','cloudflare'):
        ids,status=catalogue(provider,client)
        found=[m.alias for m in MODELS.values() if m.provider==provider and m.model in ids and allowed_provider(m)]
        enabled.update(found)
        report[provider]={'status':status,'catalogue_matches':found}
    scope={'orientations':sorted(ORIENTATIONS),'languages':sorted(LANGUAGES)}
    cfg={role:{a:scope for a in order if a in enabled} for role,order in [('author',AUTHOR_ORDER),('judge',JUDGE_ORDER)]}
    if len({MODELS[a].identity for a in enabled})<2:raise ValueError('Fewer than two independent model identities confirmed')
    return cfg,report

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--config',type=Path,required=True);p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    try:
        with httpx.Client(follow_redirects=False) as c:cfg,report=prepare(c)
        a.config.write_text(json.dumps(cfg,ensure_ascii=False),encoding='utf8')
        a.report.write_text(json.dumps({'mode':'LOCAL_PILOT_NOT_PEDAGOGIC_CERTIFICATION','providers':report,'config':cfg},ensure_ascii=False,indent=2),encoding='utf8')
        for p,r in report.items():print(p,r['status'],', '.join(r['catalogue_matches']))
        print('LOCAL_PILOT_CONFIG_OK',len(cfg['author']),'aliases')
    except (ValueError,OSError) as e:print('PILOT_CONFIG_ERROR',str(e),file=sys.stderr);sys.exit(1)
