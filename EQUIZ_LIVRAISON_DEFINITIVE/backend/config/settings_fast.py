"""Independent FAST runtime only. Refuse the known stable Supabase project."""
from .settings import *
from urllib.parse import urlsplit
import re

_stable = 'iltbddstadjeokiglvyw'
_fast = os.environ.get('EQUIZ_FAST_SUPABASE_URL','').rstrip('/')
if not re.fullmatch(r'https://[a-z0-9]{10,40}\.supabase\.co', _fast):
    raise RuntimeError('EQUIZ_FAST_SUPABASE_URL must identify the independent FAST project.')
if SUPABASE_URL.rstrip('/') != _fast or _stable in _fast:
    raise RuntimeError('FAST Supabase project mismatch or stable project refused.')
if _stable in str(DATABASES['default']['HOST']) or _stable in str(DATABASES['default']['USER']):
    raise RuntimeError('Stable database refused.')
_ref=urlsplit(_fast).hostname.split('.')[0]
_db_host=str(DATABASES['default']['HOST']);_db_user=str(DATABASES['default']['USER'])
if not (_db_host == f'db.{_ref}.supabase.co' or (_db_host.endswith('.pooler.supabase.com') and _db_user.endswith('.'+_ref))):
    raise RuntimeError('Database connection must point to the independent FAST project (direct or session pooler).')
if str(DATABASES['default']['PORT'])!='5432':
    raise RuntimeError('FAST worker requires a direct/session database connection, not transaction pooling.')
if SUPABASE_JWT_ISSUER.rstrip('/') != _fast+'/auth/v1' or SUPABASE_JWKS_URL.rstrip('/') != _fast+'/auth/v1/.well-known/jwks.json':
    raise RuntimeError('FAST Auth issuer/JWKS mismatch.')
# Optional CA file; SSL verification remains mandatory.
_ca=os.environ.get('EQUIZ_FAST_DB_CA')
if _ca: DATABASES['default']['OPTIONS']['sslrootcert']=_ca
EQUIZ_STORAGE_BASE_URL = _fast
EQUIZ_CREATION_ENABLED = (os.environ.get('EQUIZ_CREATION_ENABLED','').lower()=='true' and EQUIZ_SUPABASE_SECRET_KEY.startswith('sb_secret_'))
DEBUG=False
for _host in (os.environ.get('RAILWAY_PUBLIC_DOMAIN'),os.environ.get('RAILWAY_PRIVATE_DOMAIN'),'healthcheck.railway.app'):
    if _host: ALLOWED_HOSTS.append(_host)
_origin=os.environ.get('EQUIZ_FAST_FRONTEND_ORIGIN','').rstrip('/')
if _origin:
    if not re.fullmatch(r'https://[a-z0-9.-]+\.[a-z]{2,63}',_origin) or _origin=='https://frontend-production-efef45a5.up.railway.app':
        raise RuntimeError('Invalid or stable FAST frontend origin.')
    CORS_ALLOWED_ORIGINS.append(_origin)
SECURE_PROXY_SSL_HEADER=('HTTP_X_FORWARDED_PROTO','https')
