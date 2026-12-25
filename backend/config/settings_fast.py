# backend/config/settings_fast.py
"""Configuration de test rapide avec SQLite en mémoire."""
import os
os.environ.setdefault("DJANGO_SECRET_KEY", "fast-test-secret-key-not-for-production")
os.environ.setdefault("DB_NAME", "unused")
os.environ.setdefault("DB_USER", "unused")
os.environ.setdefault("DB_PASSWORD", "unused")
os.environ.setdefault("DB_HOST", "127.0.0.1")
os.environ.setdefault("SUPABASE_URL", "https://test.supabase.co")
os.environ.setdefault("SUPABASE_JWT_ISSUER", "https://test.supabase.co/auth/v1")
os.environ.setdefault("SUPABASE_JWT_AUDIENCE", "authenticated")
os.environ.setdefault("SUPABASE_JWKS_URL", "https://test.supabase.co/auth/v1/.well-known/jwks.json")
os.environ.setdefault("EQUIZ_CREATION_ENABLED", "false")
os.environ.setdefault("EQUIZ_SUPABASE_SECRET_KEY", "")
from .settings import *  # noqa: E402, F403
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
SUPABASE_AUTH_MOCK = True
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "testserver"]
DEBUG = True
