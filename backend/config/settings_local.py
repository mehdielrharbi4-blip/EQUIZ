"""Local application using an isolated PostgreSQL database and test Supabase project."""
from .settings import *

DEBUG = True
database = DATABASES["default"]
if database["HOST"] not in {"localhost", "127.0.0.1", "::1"}:
    raise RuntimeError("settings_local exige une base PostgreSQL sur la boucle locale.")
database["OPTIONS"] = {"sslmode": "disable"}
EQUIZ_CREATION_ENABLED = False
EQUIZ_STORAGE_BASE_URL = SUPABASE_URL.rstrip("/")
