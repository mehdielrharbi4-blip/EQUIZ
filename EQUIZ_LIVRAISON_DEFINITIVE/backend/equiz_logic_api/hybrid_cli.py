"""Trusted child protocol: emit a record immediately after independent acceptance."""
import contextlib, hashlib, json, os, sys, time, tempfile
from pathlib import Path
from adaptive import Pool, Worker, AdaptiveJournal
from api_cli import validate_context
from simple import run
from api_transport import APIError

def main():
    emit=sys.stdout
    def send(obj):
        print(json.dumps(obj,ensure_ascii=False),file=emit,flush=True)
    journal=AdaptiveJournal()
    pool=None
    try:
        if os.getenv('EQUIZ_LOGIC_API_ALLOW_COURSE')!='1':raise ValueError('authorization')
        body=json.load(sys.stdin);quota=body.pop('quota')
        validate_context(body)
        ident=hashlib.sha256(str(Path(__file__).resolve().parent).encode()).hexdigest()[:16]
        state=Path(tempfile.gettempdir())/('equiz-logic-'+ident+'.json')
        pool=Pool(journal,time.monotonic()+110,state=state,max_calls=60)
        with open(os.devnull,'w',encoding='utf8') as sink, contextlib.redirect_stdout(sink):
            r=run(body,Worker(pool,'author',body['language']),Worker(pool,'judge',body['language']),
                  journal,quota_override=quota,on_accept=lambda q:send({'question':q}))
        stop=r['stats'].get('stop','')
        category='COMPLETE' if r['complete'] else 'RATE_LIMITED' if ':429' in stop else 'UNAVAILABLE' if 'API_' in stop else 'VALIDATION'
        send({'done':category,'metrics':journal.summary()})
    except APIError as e:
        send({'done':'RATE_LIMITED' if e.status==429 else 'UNAVAILABLE','metrics':journal.summary()})
    except Exception as e:
        print('HYBRID_EXCEPTION '+type(e).__name__,file=sys.stderr,flush=True)
        send({'done':'LOCAL_ERROR','metrics':journal.summary()})
    finally:
        if pool:pool.close()

if __name__=='__main__':main()
