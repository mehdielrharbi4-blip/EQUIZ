"""Local operator launcher for the existing E-QUIZ production project.
No secrets written, no migrations; only start after explicit operator approval.
"""
import argparse
import getpass
import json
import os
from pathlib import Path
import sys
import warnings

REF = "iltbddstadjeokiglvyw"
BASE = "http://127.0.0.1:31415/v1"
ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--env-file', default='')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    try:
        url = os.environ.get('SUPABASE_URL', '').rstrip('/')
        host = os.environ.get('DB_HOST', '')
        user = os.environ.get('DB_USER', '')
        if url != f'https://{REF}.supabase.co' or not host.endswith('.pooler.supabase.com') or user != f'equiz_app.{REF}' or os.environ.get('DB_PORT', '5432') != '5432':
            raise ValueError('WrongProductionProjectOrRole')
        if not (ROOT / 'certs' / 'supabase-ca.crt').is_file():
            raise ValueError('MissingCertificate')
        # Never use the inherited cloud gateway key for local requests.
        sys.path.insert(0, str(ROOT / 'equiz_logic_api'))
        from fast_probe import read_env_file
        key = read_env_file(args.env_file).get('EQUIZ_FREELLMAPI_KEY', '') if args.env_file else ''
        if not key:
            warnings.simplefilter('error', getpass.GetPassWarning)
            key = getpass.getpass('Cle FreeLLMAPI Desktop (saisie masquee) : ').strip()
        if not key:
            raise ValueError('MissingLocalKey')
        os.environ.update(DJANGO_SETTINGS_MODULE='config.settings_railway',
                          EQUIZ_FREELLMAPI_KEY=key,
                          EQUIZ_FREE_ONLY_FREELLMAPI='1',
                          EQUIZ_LOGIC_API_ALLOW_COURSE='1',
                          EQUIZ_FAST_GATEWAY_URL=BASE)
        os.environ.pop('EQUIZ_FAST_TAILSCALE_HOST', None)
        import django
        django.setup()
        from django.db import connection, transaction
        from django.core.management import call_command
        from academics.course_knowledge import JOIN, ACTIVE, VERSION
        from academics.rag_provider import model_name
        from academics.v42_gateway import configured
        import httpx
        if not model_name() or not configured():
            raise ValueError('MissingEngineConfiguration')
        with transaction.atomic():
            with connection.cursor() as cur:
                cur.execute('SET TRANSACTION READ ONLY')
                cur.execute('SHOW transaction_read_only')
                if cur.fetchone()[0] != 'on':
                    raise ValueError('ReadOnlyRequired')
                cur.execute('SELECT current_user')
                if cur.fetchone()[0] != 'equiz_app':
                    raise ValueError('ApplicationRoleRequired')
                cur.execute("SELECT name FROM public.django_migrations WHERE app='academics'")
                migrations = {r[0] for r in cur.fetchall()}
                expected = {'0010_fastscope_fastquestion','0011_fast_private_access','0012_fastscope_targets','0013_fast_assignments'}
                if not expected <= migrations:
                    raise ValueError('MissingR42Migrations')
                cur.execute(f"""SELECT COUNT(*) FROM {JOIN}
                    JOIN equiz_rag.course_knowledge k ON k.document_id=d.id
                    WHERE {ACTIVE} AND k.state='READY' AND k.fingerprint=d.empreinte
                    AND k.analyzer_version=%s""", [VERSION])
                ready = cur.fetchone()[0]
        connection.close()
        with httpx.Client(timeout=20, trust_env=False, follow_redirects=False) as client:
            response = client.get(BASE + '/models', headers={'Authorization': 'Bearer ' + key})
            response.raise_for_status()
            models = response.json().get('data', [])
        if not isinstance(models, list) or not models:
            raise ValueError('EmptyModelCatalogue')
        print(json.dumps({'supabase':'OK','database_role':'equiz_app','freellmapi_local':'OK',
                          'catalog_models':len(models),'groq_configured':True,
                          'quiz_engine_configured':True,'documents_ready_for_reserve':ready,
                          'routing':'auto'}, indent=2), flush=True)
        if args.check:
            print('WORKER_LOCAL_PREFLIGHT_OK', flush=True)
            return 0
        print('DEMARRAGE WORKER LOCAL R4.2 - garder ce terminal ouvert', flush=True)
        call_command('analyser_cours', watch=True)
        return 0
    except KeyboardInterrupt:
        print('Worker arrete.', flush=True)
        return 0
    except Exception as exc:
        # No upstream payloads or credentials in the launcher report.
        safe = str(exc) if type(exc) is ValueError and str(exc).isidentifier() else ''
        print(json.dumps({'status':'FAILED','error_category':type(exc).__name__,'detail':safe}), file=sys.stderr)
        return 1

if __name__ == '__main__':
    raise SystemExit(main())
