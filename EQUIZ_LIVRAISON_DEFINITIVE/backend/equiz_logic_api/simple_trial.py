"""Run one real R4 request on the user's PC and retain private results."""
import argparse,json,time,secrets,os
from pathlib import Path
from fast_probe import read_env_file
from simple_quiz import execute, ORIENTATIONS


def main():
    p=argparse.ArgumentParser();p.add_argument('--benchmark',required=True);p.add_argument('--env-file',required=True);p.add_argument('--output',required=True);p.add_argument('--confirm-free-routes',action='store_true');p.add_argument('--difficulty',choices=('easy','medium','hard'),default='medium');p.add_argument('--format',choices=('single','multiple'),default='single');p.add_argument('--count',type=int,choices=(5,10,15,20),default=10);p.add_argument('--orientation',choices=tuple(ORIENTATIONS));a=p.parse_args()
    if not a.confirm_free_routes:p.error('Confirm authorized free routes and course transfer before inference.')
    env=read_env_file(a.env_file);env.update(EQUIZ_FAST_GATEWAY_URL='http://127.0.0.1:31415/v1',EQUIZ_FREE_ONLY_FREELLMAPI='1',EQUIZ_LOGIC_API_ALLOW_COURSE='1')
    root=Path(a.output);root.mkdir(parents=True,exist_ok=True);report_path=root/'rapport_partageable.json';cooldown=root/'retry_not_before.txt'
    remaining=max(0,float(cooldown.read_text())-time.time()) if cooldown.exists() else 0
    if remaining:
        print(json.dumps({'status':'quota_wait','retry_after':round(remaining+1)}));return
    body={'kb':json.loads(Path(a.benchmark).read_text(encoding='utf-8-sig'))['kb'],'difficulty':a.difficulty,'format':a.format,'count':a.count,'seed':secrets.randbits(31),'orientation':a.orientation}
    start=time.monotonic()
    try:r=execute(body,env=env,private_capture=root/f"appel_{secrets.token_hex(8)}.private")
    except (ValueError,KeyError,TypeError):r={'questions':[],'status':'configuration_or_input','retry_after':0}
    rows=r['questions'];delay=r['retry_after'];cooldown.write_text(str(time.time()+delay) if delay else '0')
    if rows:
        # Append each batch to a fresh private file, including partial successes.
        path=root/f'questions_{secrets.token_hex(8)}.private.json';path.write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
    distinct=len({' '.join(q['stem'].casefold().split()) for q in rows})
    report={'model_requested':'auto','status':r['status'],'seconds':round(time.monotonic()-start,2),'requested':a.count,'stored_batch':len(rows),'distinct_stems':distinct,'complete_quiz':distinct>=a.count,'retry_after':delay,'science_qualified':False,'diagnostics':r.get('diagnostics',{})}
    report_path.write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
