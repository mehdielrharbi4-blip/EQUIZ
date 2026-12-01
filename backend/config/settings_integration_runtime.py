"""
E-QUIZ integration runtime.

Restricted PostgreSQL application role.
Restricted browser CORS access.
Never use this configuration in production.
"""

from dotenv import dotenv_values

from .settings_integration import *


_runtime = dotenv_values(
    BASE_DIR / ".env.integration.runtime",
    interpolate=False,
)

if _runtime.get("POSTGRES_USER") != "equiz_integration_app":
    raise RuntimeError("Invalid runtime database user")

if not _runtime.get("POSTGRES_PASSWORD"):
    raise RuntimeError("Missing runtime database password")

DATABASES = {
    "default": {
        **DATABASES["default"],
        "USER": "equiz_integration_app",
        "PASSWORD": _runtime["POSTGRES_PASSWORD"],
    },
}

if (
    DATABASES["default"]["HOST"] != "127.0.0.1"
    or str(DATABASES["default"]["PORT"]) != "55433"
    or DATABASES["default"]["NAME"] != "equiz_integration"
):
    raise RuntimeError("Runtime database isolation failure")


# Restricted CORS configuration for local integration only.

INSTALLED_APPS = [
    app for app in INSTALLED_APPS
    if app != "corsheaders"
] + ["corsheaders"]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    *[
        middleware for middleware in MIDDLEWARE
        if middleware != "corsheaders.middleware.CorsMiddleware"
    ],
]

CORS_ALLOW_ALL_ORIGINS = False

CORS_ALLOWED_ORIGINS = [
    "http://localhost:3000",
]

CORS_ALLOWED_ORIGIN_REGEXES = []

CORS_URLS_REGEX = r"^/api/(?:auth/me|admin/users(?:/[0-9a-fA-F-]{36})?|admin/promotions)/$"

CORS_ALLOW_METHODS = [
    "GET",
    "POST",
    "OPTIONS",
]

CORS_ALLOW_HEADERS = [
    "authorization",
    "content-type",
]

CORS_ALLOW_CREDENTIALS = False
CORS_ALLOW_PRIVATE_NETWORK = False
CORS_PREFLIGHT_MAX_AGE = 0

# Local-only privileged key, never supplied to Next.js.
_provisioning = dotenv_values(BASE_DIR / ".env.integration.provisioning", interpolate=False)
EQUIZ_SUPABASE_SECRET_KEY = _provisioning.get("EQUIZ_SUPABASE_SECRET_KEY", "")
EQUIZ_CREATION_ENABLED = (
    isinstance(EQUIZ_SUPABASE_SECRET_KEY, str)
    and EQUIZ_SUPABASE_SECRET_KEY.startswith("sb_secret_")
    and SUPABASE_URL == "https://iltbddstadjeokiglvyw.supabase.co"
)

# E-QUIZ SHARED CORS
from config.cors_settings import configure_cors as _configure_cors

_configure_cors(globals())
del _configure_cors
