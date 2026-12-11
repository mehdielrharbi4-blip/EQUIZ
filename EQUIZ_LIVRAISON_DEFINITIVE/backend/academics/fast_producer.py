"""Private FreeLLMAPI-only process; no new cloud service or public endpoint."""
import json
import os
from pathlib import Path
import subprocess
import sys
from .rag_provider import GenerationError

def produce(body):
    root=Path(__file__).resolve().parents[1]/'equiz_logic_api'
    allowed={'PATH','SYSTEMROOT','WINDIR','TEMP','TMP','USERPROFILE','HOME','APPDATA','LOCALAPPDATA',
             'EQUIZ_FREELLMAPI_KEY','EQUIZ_FREE_ONLY_FREELLMAPI','EQUIZ_LOGIC_API_ALLOW_COURSE',
             'EQUIZ_FAST_GATEWAY_URL','EQUIZ_FAST_TAILSCALE_HOST'}
    env={k:v for k,v in os.environ.items() if k.upper() in allowed}
    env.update(PYTHONUTF8='1',PYTHONIOENCODING='utf-8')
    try:
        p=subprocess.run([sys.executable,'-u',str(root/'simple_quiz.py')],input=json.dumps(body,ensure_ascii=False).encode(),capture_output=True,cwd=root,env=env,timeout=140)
    except (subprocess.TimeoutExpired, OSError) as exc:
        raise GenerationError('GENERATOR_UNAVAILABLE',503) from exc
    if p.returncode or len(p.stdout)>2*1024*1024:
        raise GenerationError('GENERATOR_UNAVAILABLE',503)
    return json.loads(p.stdout)
