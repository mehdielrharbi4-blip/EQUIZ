"""Single bounded real FAST batch on the user's PC. No DB, no Railway, no secret output.
Run again explicitly after the recorded cooldown to append to the private bank.
A structurally accepted question is not a human scientific qualification.
"""
import argparse
from collections import Counter
import hashlib
import json
import math
import os
from pathlib import Path
import re
import secrets
import sys
import time
from contextlib import contextmanager
from fast_probe import read_env_file
from api_cli import validate_context
from context_quality import notation_problem
from combined_engine import passage_id
from bank_cli import execute

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from academics.v42_contract import convert_rows, canonical


def initial_state(digest):
    return dict(benchmark_sha256=digest, questions=[], batches=[], retry_not_before=0)


def load_state(path, digest):
    state=json.loads(path.read_text(encoding='utf-8')) if path.exists() else initial_state(digest)
    if state['benchmark_sha256'] != digest or not isinstance(state['questions'],list) or not isinstance(state['batches'],list):
        raise ValueError('state_mismatch')
    return state


def save_state(path, state):
    tmp=path.with_suffix('.tmp')
    with tmp.open('w',encoding='utf-8') as f:
        json.dump(state,f,ensure_ascii=False,indent=2,allow_nan=False)
        f.flush();os.fsync(f.fileno())
    tmp.replace(path)


@contextmanager
def local_lock(path):
    try:
        fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
    except FileExistsError:
        raise ValueError('another_trial_or_stale_lock') from None
    os.close(fd)
    try:yield
    finally:path.unlink(missing_ok=True)


def accepted_rows(kb, existing, rows):
    seen={canonical(convert_rows([q],kb,[],'fr',direct=True)[0][0]['stem']) for q in existing}
    fresh=[]
    for q in rows:
        try:
            review=q['fast_review']; author=review['author_route'];judge=review['judge_route']
            if review['approved'] is not True or not all(isinstance(x,str) and re.fullmatch(r'[\w./:@-]{3,150}',x,re.ASCII) and '/' in x for x in (author,judge)) or author.rsplit('/',1)[-1].lower()==judge.rsplit('/',1)[-1].lower():continue
            stem=canonical(convert_rows([q],kb,[],'fr',direct=True)[0][0]['stem'])
            if stem not in seen:seen.add(stem);fresh.append(q)
        except (ValueError,TypeError,KeyError,IndexError):continue
    return fresh


def trial(args):
    raw=Path(args.benchmark).read_bytes(); body=json.loads(raw);validate_context(body)
    if body['language']!='fr' or body['selected']:raise ValueError('benchmark_contract')
    kb=body['kb']; items=[i for d in kb['documents'] for i in d['items']]
    report=dict(source_items=len(items),distinct_passages=len({passage_id(i) for i in items}),
                notation_flagged=sum(notation_problem(i['texte_source']) for i in items),
                pipeline_attempted=False,science_qualified=False)
    if not args.live:return report
    if not args.confirm_free_routes:raise ValueError('confirm_free_routes_required')
    # Do not inherit remote API keys, proxy settings, or a different destination.
    settings=read_env_file(args.env_file)
    if not settings.get('EQUIZ_FREELLMAPI_KEY'):raise ValueError('missing_local_key')
    for name in ('EQUIZ_FAST_AUTHOR_MODEL','EQUIZ_FAST_JUDGE_MODEL','EQUIZ_FAST_TAILSCALE_HOST'):
        os.environ.pop(name,None)
    os.environ.update(settings)
    os.environ.update(EQUIZ_FREE_ONLY_FREELLMAPI='1',EQUIZ_LOGIC_API_ALLOW_COURSE='1',EQUIZ_FAST_GATEWAY_URL='http://127.0.0.1:31415/v1')
    output=Path(args.output).resolve(); output.mkdir(parents=True,exist_ok=True)
    state_path=output/'questions.private.json'
    with local_lock(output/'trial.lock'):
        state=load_state(state_path,hashlib.sha256(raw).hexdigest())
        remaining=max(0,math.ceil(state['retry_not_before']-time.time()))
        if remaining:
            report.update(status='quota_wait',retry_after=remaining,accepted_total=len(state['questions']))
            return report
        existing=state['questions']; body['history']=[dict(question=q['question'],contexte=q['contexte'],source_hash=hashlib.sha256(q['references'][0]['extrait'].encode()).hexdigest()) for q in existing]
        body['source_usage']=dict(Counter(q['source_key'] for q in existing));body['seed']=secrets.randbits(31)
        started=time.monotonic(); result=execute(body); elapsed=round(time.monotonic()-started,2)
        fresh=accepted_rows(kb,existing,result.get('questions',[])); existing.extend(fresh)
        delay=result.get('retry_after',0)
        if not isinstance(delay,(float,int)) or not math.isfinite(delay) or delay<0:raise ValueError('invalid_cooldown')
        state['retry_not_before']=time.time()+delay if delay else 0
        events={k:v for k,v in result.get('metrics',{}).get('events',{}).items() if re.fullmatch(r'[A-Za-z0-9_.:-]{1,100}',k) and type(v) is int}
        report.update(status='quota_wait' if delay else ('batch_accepted' if fresh else 'no_valid_question'),pipeline_attempted=True,seconds=elapsed,accepted_batch=len(fresh),accepted_total=len(existing),retry_after=delay,events=events)
        state['batches'].append(report);save_state(state_path,state)
        # The only shareable file contains counts and categories, no question content or secret.
        save_state(output/'rapport_partageable.json',report)
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--benchmark',required=True);parser.add_argument('--env-file');parser.add_argument('--output');parser.add_argument('--live',action='store_true');parser.add_argument('--confirm-free-routes',action='store_true')
    args=parser.parse_args()
    if args.live and (not args.env_file or not args.output):parser.error('--live requires --env-file and --output')
    try:report=trial(args)
    except Exception as exc:
        report={'status':'error','error_category':type(exc).__name__,'science_qualified':False}
    print(json.dumps(report,ensure_ascii=True,indent=2))
    return int(report.get('status')=='error')


if __name__=='__main__':raise SystemExit(main())
