from .settings import *

DEBUG = False

for host in (
    os.environ.get("RAILWAY_PUBLIC_DOMAIN"),
    os.environ.get("RAILWAY_PRIVATE_DOMAIN"),
    "healthcheck.railway.app",
):
    if host:
        ALLOWED_HOSTS.append(host)

SECURE_PROXY_SSL_HEADER = (
    "HTTP_X_FORWARDED_PROTO", "https"
)

# EQUIZ RAILWAY FRONTEND
CORS_ALLOWED_ORIGINS = list(CORS_ALLOWED_ORIGINS)

CORS_ALLOWED_ORIGINS.extend([
    "https://frontend-production-efef45a5.up.railway.app",
    "https://equiz-emines.up.railway.app",
])
