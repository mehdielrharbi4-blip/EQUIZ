"""Offline test configuration using the real API policy and SQLite."""
import os

# Ensure the imported production settings never inherit a live database or auth issuer.
os.environ.update({
    "DJANGO_SECRET_KEY": "offline-test-configuration-only",
    "DB_NAME": "unused",
    "DB_USER": "unused",
    "DB_PASSWORD": "unused",
    "DB_HOST": "127.0.0.1",
    "SUPABASE_URL": "https://test.supabase.co",
    "SUPABASE_JWT_ISSUER": "https://test.supabase.co/auth/v1",
    "SUPABASE_JWT_AUDIENCE": "authenticated",
    "SUPABASE_JWKS_URL": "https://test.supabase.co/auth/v1/.well-known/jwks.json",
    "EQUIZ_CREATION_ENABLED": "false",
    "EQUIZ_SUPABASE_SECRET_KEY": "",
})

from .settings import *  # noqa: E402, F403

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
SUPABASE_AUTH_MOCK = True
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "testserver"]
