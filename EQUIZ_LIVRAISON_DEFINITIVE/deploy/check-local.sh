#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
# No generation, no DB writes; show no secrets.
docker compose --env-file .env.deploy -f compose.deploy.yaml config --quiet
docker compose --env-file .env.deploy -f compose.deploy.yaml ps
curl -fsS http://127.0.0.1:8000/api/health/
printf '\n'
docker compose --env-file .env.deploy -f compose.deploy.yaml exec -T backend python - <<'PYCHECK'
import os, httpx, django
os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings_deploy')
django.setup()
from academics.v42_gateway import configured
from django.db import connection
assert configured(), 'Gateway environment incomplete'
with connection.cursor() as c:
    c.execute("SELECT current_user, to_regclass('public.site_report') IS NOT NULL")
    role, report = c.fetchone()
    if role == 'postgres': raise SystemExit('Refuse owner as application role')
    assert report, 'site_report missing: apply authorized migration separately'
print('Database connection OK; site_report exists')
r = httpx.get('http://127.0.0.1:31415/v1/models',headers={'Authorization':'Bearer '+os.environ['EQUIZ_FREELLMAPI_KEY']},timeout=15,trust_env=False)
r.raise_for_status()
print('FreeLLMAPI reachable; models:',len(r.json().get('data',[])))
PYCHECK
