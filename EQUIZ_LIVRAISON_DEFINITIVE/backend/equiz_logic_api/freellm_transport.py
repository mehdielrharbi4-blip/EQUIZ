"""Pinned-model FreeLLMAPI transport, for the local E-QUIZ prototype only.
The gateway owns upstream credentials and quotas. No automatic paid fallback.
"""
import os, re, time
import httpx
from adaptive import Model, MODELS, ORIENTATIONS, LANGUAGES, RemoteError, retry_seconds, allowed_provider
from api_transport import APIError
from simple import Invalid

URL = 'http://127.0.0.1:31415/v1/chat/completions'
KEY = 'EQUIZ_FREELLMAPI_KEY'
# Exact IDs from the user's /v1/models catalogue. Distinct role families.
AUTHOR = (
 ('fl-gemma26','gemma-4-26b-a4b-it','gemma4-26b'),
 ('fl-qwen','qwen3.8-27b','qwen38-27b'),
 ('fl-mistral','mistral-small-3.1-24b','mistral-small-31'),
 ('fl-gemini','gemini-3.5-flash','gemini35-flash'),
 ('fl-llama','llama-3.3-70b','llama33-70b'),
)
JUDGE = (
 ('fl-oss120','gpt-oss-120b','oss120'),
 ('fl-glm','glm-4.7-flash','glm47-flash'),
 ('fl-gemma31','gemma-4-31b-it','gemma4-31b'),
 ('fl-oss20','gpt-oss-20b','oss20'),
 ('fl-nemotron','nemotron-3-ultra-550b','nemotron3-ultra'),
)
# Accept only known equivalent upstream names, not arbitrary route aliases.
ROUTE_NAMES = {
 'fl-gemma26': {'gemma-4-26b-a4b-it','gemma-4-26b-a4b','gemma-4-26b-it','gemma-4-26b'},
 'fl-qwen': {'qwen3.8-27b','qwen-3.8-27b'},
 'fl-mistral': {'mistral-small-3.1-24b','mistral-small-3.1-24b-instruct','mistral-small-3.1-24b-instruct-2503'},
 'fl-gemini': {'gemini-3.5-flash'},
 'fl-llama': {'llama-3.3-70b','llama-3.3-70b-instruct','llama-3.3-70b-fp8-fast','llama-3.3-70b-instruct-fp8-fast'},
 'fl-oss120': {'gpt-oss-120b'},
 'fl-glm': {'glm-4.7-flash'},
 'fl-gemma31': {'gemma-4-31b','gemma-4-31b-it'},
 'fl-oss20': {'gpt-oss-20b'},
 'fl-nemotron': {'nemotron-3-ultra-550b','nemotron-3-ultra-550b-a55b'},
}

def config():
    for alias,model,identity in AUTHOR+JUDGE:
        MODELS[alias]=Model(alias,'freellmapi',model,identity,KEY)
    scope={'orientations':sorted(ORIENTATIONS),'languages':sorted(LANGUAGES)}
    return {r:{a:scope for a,_,_ in rows} for r,rows in (('author',AUTHOR),('judge',JUDGE))}


def route_identity(model, response):
    # FreeLLMAPI documents X-Routed-Via: <platform>/<model>.
    # No unverified fallback, no assumption that a virtual name is the actual model.
    route=response.headers.get('x-routed-via','').strip().lower()
    if not re.fullmatch(r'[a-z0-9_.@:/-]{3,300}',route) or '/' not in route:
        raise Invalid('missing actual routed model')
    name=route.rsplit('/',1)[-1].removesuffix(':free')
    if name not in ROUTE_NAMES[model.alias]:
        raise Invalid('unexpected routed model')
    return model.identity


def send_request(pool,model,body):
    if not allowed_provider(model):raise APIError(403,'API_FREE_ONLY_REQUIRED')
    # Explicit model id; free gateway manages same-model upstream failover.
    body=dict(body)
    body['max_tokens']=body.pop('max_completion_tokens')
    body.pop('reasoning_effort',None)
    body['stream']=False
    remaining=pool.deadline-time.monotonic()
    if remaining<=0:raise APIError(503,'API_DEADLINE')
    try:
        r=pool.client.post(URL,headers={'Authorization':'Bearer '+os.environ[KEY]},json=body,timeout=min(55,remaining))
    except httpx.HTTPError as exc:
        pool.journal.event(model.alias,'NETWORK_'+type(exc).__name__)
        raise RemoteError(503,'API_NETWORK',model.alias,15) from exc
    if r.status_code==413:return r
    if r.status_code!=200:
        status=r.status_code
        retry=retry_seconds(r.headers)
        # An upstream failure from one pinned model must not blacklist the entire gateway.
        if status==429:
            raise RemoteError(429,'QUOTA_UNKNOWN',model.alias,max(1,retry if retry is not None else 60))
        if status==401:
            raise RemoteError(401,'API_ACCESS_OR_BILLING','freellmapi',600)
        if status in (402,403,404,400,422):
            raise RemoteError(status,'API_MODEL_OR_SCHEMA',model.alias,300)
        raise RemoteError(status,'API_HTTP_'+str(status),model.alias,20)
    # Log billed usage even if the gateway served an unexpected family.
    try: tokens=r.json().get('usage',{}).get('total_tokens',0)
    except (ValueError,AttributeError,TypeError):tokens=0
    pool.journal.event(model.alias,'gateway_response',tokens if type(tokens) is int else 0)
    try:route_identity(model,r)
    except Invalid:
        pool.journal.event(model.alias,'ROUTE_UNVERIFIED')
        raise RemoteError(503,'API_MODEL_OR_SCHEMA',model.alias,300) from None
    return r
