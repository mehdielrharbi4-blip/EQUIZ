"""
E-QUIZ local integration configuration.

Real Supabase authentication.
Local PostgreSQL database only.
Never use this configuration in production.
"""

import sys

from dotenv import dotenv_values

from .settings import *


INTEGRATION_ENV_FILE = BASE_DIR / ".env.integration"

if not INTEGRATION_ENV_FILE.is_file():
    raise RuntimeError("Integration environment file missing")

_integration = dotenv_values(
    INTEGRATION_ENV_FILE,
    interpolate=False,
)

if _integration.get("POSTGRES_DB") != "equiz_integration":
    raise RuntimeError("Invalid integration database")

if _integration.get("POSTGRES_USER") != "equiz_integration_user":
    raise RuntimeError("Invalid integration database user")

if not _integration.get("POSTGRES_PASSWORD"):
    raise RuntimeError("Integration database password missing")

SECRET_KEY = _integration.get(
    "DJANGO_INTEGRATION_SECRET_KEY"
)

if not SECRET_KEY or len(SECRET_KEY) < 64:
    raise RuntimeError("Invalid integration secret key")

SECRET_KEY_FALLBACKS = []

DEBUG = False

ALLOWED_HOSTS = [
    "localhost",
    "127.0.0.1",
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": "equiz_integration",
        "USER": "equiz_integration_user",
        "PASSWORD": _integration["POSTGRES_PASSWORD"],
        "HOST": "127.0.0.1",
        "PORT": "55433",
        "CONN_MAX_AGE": 0,
        "OPTIONS": {
            "sslmode": "disable",
            "connect_timeout": 5,
        },
        "TEST": {
            "NAME": "test_equiz_integration",
        },
    },
}

DATABASE_ROUTERS = []

# Automated tests must use the dedicated test configuration.
if sys.argv[1:2] == ["test"]:
    raise RuntimeError(
        "Use config.settings_test for automated tests"
    )

# Supabase authentication must use the same project
# as the frontend.
_frontend_env = dotenv_values(
    BASE_DIR.parent / "frontend" / ".env.local",
    interpolate=False,
)

if SUPABASE_URL != _frontend_env.get(
    "NEXT_PUBLIC_SUPABASE_URL"
):
    raise RuntimeError("Supabase project mismatch")

if not SUPABASE_URL.startswith("https://"):
    raise RuntimeError("Supabase HTTPS required")

if SUPABASE_JWT_ISSUER != SUPABASE_URL.rstrip("/") + "/auth/v1":
    raise RuntimeError("Invalid Supabase JWT issuer")

if SUPABASE_JWKS_URL != (
    SUPABASE_JWT_ISSUER + "/.well-known/jwks.json"
):
    raise RuntimeError("Invalid Supabase JWKS URL")

if SUPABASE_JWT_ALGORITHM != "ES256":
    raise RuntimeError("Invalid JWT algorithm")

if SUPABASE_JWT_AUDIENCE != "authenticated":
    raise RuntimeError("Invalid JWT audience")

SUPABASE_AUTH_MOCK = False

# No real Django email delivery or AI processing.
EMAIL_BACKEND = (
    "django.core.mail.backends.locmem.EmailBackend"
)

AI_SERVICE_MOCK = True

CACHES = {
    "default": {
        "BACKEND": (
            "django.core.cache.backends.locmem.LocMemCache"
        ),
        "LOCATION": "equiz-integration-cache",
    },
}
