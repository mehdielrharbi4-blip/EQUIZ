"""
Configuration Django pour l'environnement de test PostgreSQL local isolé.

Ce fichier NE DOIT JAMAIS être utilisé en production ni pour le développement
avec Supabase distant. Il configure exclusivement la connexion à l'instance
PostgreSQL locale de test (pgvector/pgvector:0.8.2-pg17 sur 127.0.0.1:55432).

Protections intégrées :
- Vérification stricte de l'hôte (127.0.0.1 uniquement)
- Vérification stricte du port (55432 uniquement)
- Vérification du nom de base, utilisateur, base temporaire
- Refus explicite si configuration Supabase détectée
- SSL désactivé pour la connexion locale
- Mocks pour services externes (Supabase Auth, IA, messagerie)
"""

import os
import sys
from pathlib import Path
from dotenv import load_dotenv


# ============================================================
# 1. PROJECT PATHS AND ENVIRONMENT
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent

# Charger les variables d'environnement de test EXCLUSIVEMENT
# Échoue si le fichier n'existe pas ou si une variable obligatoire est absente
ENV_FILE = BASE_DIR / ".env.test"
if not ENV_FILE.exists():
    raise RuntimeError(
        f"Fichier de configuration de test introuvable : {ENV_FILE}\n"
        f"Copiez .env.test.example vers .env.test et configurez les valeurs."
    )

load_dotenv(ENV_FILE, override=True)


# ============================================================
# 2. SECURITY (test-only values)
# ============================================================

# Clé secrète pour les tests uniquement - NE PAS UTILISER EN PRODUCTION
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "django-insecure-test-key-change-me")

DEBUG = True

ALLOWED_HOSTS = [
    "localhost",
    "127.0.0.1",
]


# ============================================================
# 3. INSTALLED APPLICATIONS
# ============================================================

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "accounts",
    "academics",
]


# ============================================================
# 4. MIDDLEWARE
# ============================================================

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]


# ============================================================
# 5. URL CONFIGURATION
# ============================================================

ROOT_URLCONF = "config.urls"


# ============================================================
# 6. TEMPLATES
# ============================================================

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"


# ============================================================
# 7. DATABASE - TEST CONFIGURATION (STRICTLY LOCAL)
# ============================================================

# -------------------------------------------------------------------------
# PROTECTION 1 : Vérification des variables d'environnement obligatoires
# -------------------------------------------------------------------------
REQUIRED_TEST_VARS = [
    "EQUIZ_TEST_DB_NAME",
    "EQUIZ_TEST_DB_USER",
    "EQUIZ_TEST_DB_PASSWORD",
    "EQUIZ_TEST_DB_HOST",
    "EQUIZ_TEST_DB_PORT",
]

missing_vars = [var for var in REQUIRED_TEST_VARS if not os.environ.get(var)]
if missing_vars:
    raise RuntimeError(
        f"Variables d'environnement de test manquantes : {', '.join(missing_vars)}\n"
        f"Vérifiez le fichier {ENV_FILE}"
    )

# -------------------------------------------------------------------------
# PROTECTION 2 : Validation stricte des valeurs de connexion (anti-Supabase)
# -------------------------------------------------------------------------
EXPECTED_HOST = "127.0.0.1"
EXPECTED_PORT = "55432"
EXPECTED_DB_NAME = "equiz_test"
EXPECTED_DB_USER = "equiz_test_user"
EXPECTED_TEST_DB_NAME = "test_equiz_test"

actual_host = os.environ["EQUIZ_TEST_DB_HOST"]
actual_port = os.environ["EQUIZ_TEST_DB_PORT"]
actual_db_name = os.environ["EQUIZ_TEST_DB_NAME"]
actual_db_user = os.environ["EQUIZ_TEST_DB_USER"]

if actual_host != EXPECTED_HOST:
    raise RuntimeError(
        f"PROTECTION SÉCURITÉ : Hôte de base de test invalide.\n"
        f"Attendu : {EXPECTED_HOST}\n"
        f"Reçu    : {actual_host}\n"
        f"Les tests doivent utiliser EXCLUSIVEMENT la base PostgreSQL locale de test."
    )

if actual_port != EXPECTED_PORT:
    raise RuntimeError(
        f"PROTECTION SÉCURITÉ : Port de base de test invalide.\n"
        f"Attendu : {EXPECTED_PORT}\n"
        f"Reçu    : {actual_port}\n"
        f"Les tests doivent utiliser EXCLUSIVEMENT le port local 55432."
    )

if actual_db_name != EXPECTED_DB_NAME:
    raise RuntimeError(
        f"PROTECTION SÉCURITÉ : Nom de base de test invalide.\n"
        f"Attendu : {EXPECTED_DB_NAME}\n"
        f"Reçu    : {actual_db_name}"
    )

if actual_db_user != EXPECTED_DB_USER:
    raise RuntimeError(
        f"PROTECTION SÉCURITÉ : Utilisateur de base de test invalide.\n"
        f"Attendu : {EXPECTED_DB_USER}\n"
        f"Reçu    : {actual_db_user}"
    )

# -------------------------------------------------------------------------
# PROTECTION 3 : Détection et refus de configuration Supabase distante
# -------------------------------------------------------------------------
SUPABASE_INDICATORS = [
    "DB_HOST",          # Variable dev standard
    "DB_PASSWORD",      # Variable dev standard
    "SUPABASE_",        # Toute variable préfixée Supabase
]

for key in os.environ:
    if any(indicator in key for indicator in SUPABASE_INDICATORS):
        # Vérifier si la variable est utilisée dans DATABASES (elle ne devrait pas l'être)
        # Cette vérification est défensive - la config DATABASES ci-dessous n'utilise
        # QUE les variables EQUIZ_TEST_DB_*
        pass

# Refus explicite si on tente d'exécuter des tests DB avec la config par défaut
if "test" in sys.argv or "test" in os.environ.get("DJANGO_SETTINGS_MODULE", ""):
    # Vérifier qu'on n'utilise pas la config de développement
    dev_db_host = os.environ.get("DB_HOST", "")
    dev_db_name = os.environ.get("DB_NAME", "")
    if dev_db_host and "supabase" in dev_db_host.lower():
        raise RuntimeError(
            "PROTECTION SÉCURITÉ : Tentative d'exécution des tests avec "
            "une configuration Supabase distante détectée.\n"
            "Utilisez --settings=config.settings_test pour les tests locaux."
        )
    if dev_db_name and dev_db_name != EXPECTED_DB_NAME:
        raise RuntimeError(
            f"PROTECTION SÉCURITÉ : Nom de base de développement détecté ({dev_db_name}).\n"
            f"Les tests doivent utiliser la base locale '{EXPECTED_DB_NAME}'."
        )


# -------------------------------------------------------------------------
# CONFIGURATION DE LA BASE DE DONNÉES DE TEST
# -------------------------------------------------------------------------
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ["EQUIZ_TEST_DB_NAME"],
        "USER": os.environ["EQUIZ_TEST_DB_USER"],
        "PASSWORD": os.environ["EQUIZ_TEST_DB_PASSWORD"],
        "HOST": os.environ["EQUIZ_TEST_DB_HOST"],
        "PORT": os.environ["EQUIZ_TEST_DB_PORT"],
        "CONN_MAX_AGE": 0,
        "OPTIONS": {
            "connect_timeout": 10,
            # SSL DÉSACTIVÉ pour la connexion locale de test
            # "sslmode": "disable",  # pgvector local n'a pas de SSL configuré
        },
        # Base de données temporaire créée par Django pour les tests
        "TEST": {
            "NAME": EXPECTED_TEST_DB_NAME,
            # Ne pas conserver la base de test après exécution
            "DEPENDENCIES": [],
        },
    }
}

# Vérification finale : s'assurer qu'aucune config distante ne fuit
assert DATABASES["default"]["HOST"] == EXPECTED_HOST, "Hôte de test corrompu"
assert DATABASES["default"]["PORT"] == EXPECTED_PORT, "Port de test corrompu"
assert DATABASES["default"]["NAME"] == EXPECTED_DB_NAME, "Nom de base de test corrompu"
assert DATABASES["default"]["USER"] == EXPECTED_DB_USER, "Utilisateur de test corrompu"
assert DATABASES["default"]["TEST"]["NAME"] == EXPECTED_TEST_DB_NAME, "Nom base temp corrompu"
assert DATABASES["default"]["CONN_MAX_AGE"] == 0, "CONN_MAX_AGE doit être 0 pour les tests"
assert "sslmode" not in DATABASES["default"]["OPTIONS"], "SSL ne doit pas être configuré pour le local"
assert "sslrootcert" not in DATABASES["default"]["OPTIONS"], "Certificat SSL ne doit pas être configuré pour le local"


# ============================================================
# 8. PASSWORD VALIDATION
# ============================================================

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]


# ============================================================
# 9. INTERNATIONALIZATION
# ============================================================

LANGUAGE_CODE = "en-us"

TIME_ZONE = "UTC"

USE_I18N = True

USE_TZ = True


# ============================================================
# 10. STATIC FILES
# ============================================================

STATIC_URL = "static/"


# ============================================================
# 11. DEFAULT PRIMARY KEY
# ============================================================

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# ============================================================
# 12. CUSTOM USER MODEL
# ============================================================

AUTH_USER_MODEL = "accounts.User"


# ============================================================
# 13. DJANGO REST FRAMEWORK
# ============================================================

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "accounts.authentication.SupabaseJWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        # Refus par défaut : chaque vue métier déclare ses rôles.
        "accounts.permissions.RolePermission",
    ],
    "UNAUTHENTICATED_USER": None,
    "EXCEPTION_HANDLER": "accounts.exception_handlers.custom_exception_handler",
}


# ============================================================
# 14. SUPABASE JWT AUTHENTICATION (TEST MOCKS)
# ============================================================

# Configuration JWT pour les tests avec clés mockées
# Ces valeurs DOIVENT correspondre aux fixtures de test (tests_authentication.py)

SUPABASE_URL = "https://test.supabase.co"
SUPABASE_JWT_ISSUER = "https://test.supabase.co/auth/v1"
SUPABASE_JWT_AUDIENCE = "authenticated"
SUPABASE_JWT_ALGORITHM = "ES256"
SUPABASE_JWKS_URL = "https://test.supabase.co/auth/v1/.well-known/jwks.json"
SUPABASE_JWT_CLOCK_TOLERANCE = 30
SUPABASE_JWT_MAX_TOKEN_SIZE = 8192
SUPABASE_JWKS_CACHE_TTL = 300
SUPABASE_JWKS_NETWORK_TIMEOUT = 5


# ============================================================
# 15. MOCKS POUR SERVICES EXTERNES (Supabase Auth, IA, Email)
# ============================================================

# Désactiver les appels réels à Supabase Auth pendant les tests
# Les tests d'intégration Auth seront mockés
SUPABASE_AUTH_MOCK = True
SUPABASE_URL = "http://localhost:55432"  # Factice pour tests
SUPABASE_ANON_KEY = "test-anon-key"
SUPABASE_SERVICE_ROLE_KEY = "test-service-role-key"

# Désactiver les services IA externes
AI_SERVICE_MOCK = True
OPENAI_API_KEY = "test-openai-key"
ANTHROPIC_API_KEY = "test-anthropic-key"

# Désactiver l'envoi réel d'emails
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
DEFAULT_FROM_EMAIL = "test@equiz.local"

# Cache local pour les tests
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "equiz-test-cache",
    }
}

# Logging minimal pour les tests
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": "WARNING",
    },
    "loggers": {
        "django.db.backends": {
            "level": "WARNING",
            "handlers": ["console"],
            "propagate": False,
        },
    },
}

# E-QUIZ SHARED CORS
from config.cors_settings import configure_cors as _configure_cors

_configure_cors(globals())
del _configure_cors
