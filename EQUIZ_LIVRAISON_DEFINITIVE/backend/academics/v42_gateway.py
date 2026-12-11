"""Call the E-QUIZ combined worker and validate its result before issuing a quiz."""
import json
import secrets
from django.db import connection
from . import course_knowledge as ck
from .rag_provider import GenerationError
from .generation_cancel import current_cancel, run_worker
from .v42_contract import ContractError, snapshot, convert, digest
from .catalog import module_orientations

import logging as _logging
import os as _os
import subprocess as _subprocess
import sys as _sys
from pathlib import Path as _Path

_api_log = _logging.getLogger(__name__)

def build(docs,config,module):
    docs=list(docs)
    if {str(d.pk) for d in docs}!={str(d) for d in config['documents']}:
        raise GenerationError('SOURCES_CHANGED',409)
    try:
        allowed=module_orientations(module)
        if config.get('orientations') and not set(config['orientations'])<=set(allowed):
            raise GenerationError('ORIENTATION_NOT_ALLOWED',400)
        kb,_=snapshot(docs,ck.read_knowledge([d.pk for d in docs]),module.pk,None,None,ck.VERSION)
        return kb,allowed
    except (ContractError,TypeError,KeyError) as e:
        raise GenerationError('SOURCES_INSUFFICIENT',422,upstream_detail=str(e)) from e


def configured():
    return bool(_os.environ.get('EQUIZ_FREE_ONLY_FREELLMAPI') == '1' and
                _os.environ.get('EQUIZ_LOGIC_API_ALLOW_COURSE') == '1' and
                (_Path(__file__).resolve().parents[1] / 'equiz_logic_api' / 'simple_quiz.py').is_file())

def generate(kb, selected, config, previous):
    from .fast_bank import generate as from_reserve
    return from_reserve(kb, selected, config, previous)


def _generate_live_legacy(kb, selected, config, previous):
    if not configured() or not _os.environ.get('EQUIZ_FREELLMAPI_KEY'):
        raise GenerationError('GENERATOR_UNCONFIGURED',503)
    if connection.in_atomic_block or not connection.get_autocommit():
        raise GenerationError('GENERATOR_UNAVAILABLE',503)
    history = [row if isinstance(row, dict) else {"question": row} for row in previous[:100]]
    body = {'kb':kb, 'selected':selected, 'language':config.get('language','fr'), 'seed':secrets.randbelow(2**31),
            'history':history}
    raw = json.dumps(body,ensure_ascii=False).encode('utf-8')
    if len(raw)>12*1024*1024:
        raise GenerationError('SOURCES_INSUFFICIENT',422)
    # Close DB before remote inference; retain the issuance rechecks in generation_view.
    connection.close()
    root = _Path(__file__).resolve().parents[1]/'equiz_logic_api'
    allowed = {'PATH','SYSTEMROOT','WINDIR','TEMP','TMP','USERPROFILE','HOME','APPDATA','LOCALAPPDATA','EQUIZ_FREELLMAPI_KEY','EQUIZ_FREE_ONLY_FREELLMAPI','EQUIZ_LOGIC_API_ALLOW_COURSE'}
    env = {k:v for k,v in _os.environ.items() if k.upper() in allowed}
    env.update(PYTHONIOENCODING='utf-8',PYTHONUTF8='1',EQUIZ_QUIZ_TRANSPORT='freellmapi')
    _api_log.warning('LOGIC_TRANSPORT | FREELLMAPI_COMBINED | auto | unrestricted batches')
    try:
        p = run_worker([_sys.executable,'-u',str(root/'api_cli.py')], raw=raw, cwd=root, env=env, cancel=current_cancel.get())
        # Only structured, allowlisted numeric counters are logged (never arbitrary stderr).
        for line in p.stderr.decode('utf8',errors='replace').splitlines():
            if line.startswith('LOGIC_API_EXCEPTION '):
                from re import fullmatch
                if fullmatch(r'LOGIC_API_EXCEPTION [a-zA-Z0-9_]{1,80}',line):_api_log.warning('%s',line)
            if line.startswith('ADAPTIVE_METRICS '):
                try:
                    metrics=json.loads(line[len('ADAPTIVE_METRICS '):])
                    from re import fullmatch
                    if set(metrics)=={'accepted','events','tokens'} and type(metrics['accepted']) is int and all(isinstance(metrics[k],dict) and all(isinstance(a,str) and fullmatch(r'[a-zA-Z0-9_.:\-]{1,100}',a) and type(v) is int for a,v in metrics[k].items()) for k in ('events','tokens')):
                        _api_log.warning('LOGIC_API_METRICS | %s',json.dumps(metrics))
                except (ValueError,TypeError,KeyError):pass
        if p.returncode or len(p.stdout)>2*1024*1024:
            raise GenerationError('GENERATOR_UNAVAILABLE',503)
        result = json.loads(p.stdout)
    except (_subprocess.TimeoutExpired, OSError, ValueError) as exc:
        raise GenerationError('GENERATOR_UNAVAILABLE',503) from exc
    if not isinstance(result,dict):
        raise GenerationError('GENERATOR_INVALID_OUTPUT',422)
    if result.get('error'):
        _api_log.warning('LOGIC_API_FAILED | category=%s', result['error'] if result['error'] in ('RATE_LIMITED','UNAVAILABLE','INVALID_OUTPUT') else 'OTHER')
    if result.get('error')=='INSUFFICIENT_SOURCES':
        raise GenerationError('SOURCES_INSUFFICIENT',422)
    if result.get('error')=='RATE_LIMITED':
        reason = result.get('reason','QUOTA_UNKNOWN')
        if reason not in ('QUOTA_DAILY_TOKENS','QUOTA_DAILY_REQUESTS','QUOTA_REQUEST_TOO_LARGE','QUOTA_UNKNOWN'):
            reason = 'QUOTA_UNKNOWN'
        raise GenerationError('GENERATOR_RATE_LIMITED',429,upstream_detail=reason)
    if result.get('error')=='UNAVAILABLE':
        raise GenerationError('GENERATOR_UNAVAILABLE',503)
    if result.get('error'):
        raise GenerationError('GENERATOR_INVALID_OUTPUT',422)
    try:
        converted = convert(result,kb,selected,body['language'],[r["question"] for r in history],direct=True)
    except (ContractError,TypeError,KeyError) as exc:
        raise GenerationError('GENERATOR_INVALID_OUTPUT',422,upstream_detail=str(exc)) from exc
    _api_log.warning('LOGIC_API_OK | FREELLMAPI_COMBINED | 10 questions | local checks only')
    return converted
