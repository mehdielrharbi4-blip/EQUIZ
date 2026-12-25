import os
from pathlib import Path
from dotenv import load_dotenv


# ============================================================
# 1. PROJECT PATHS AND ENVIRONMENT
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


# ============================================================
# 2. SECURITY
# ============================================================

SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]

DEBUG = os.environ.get("DJANGO_DEBUG", "False").lower() == "true"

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
# 7. DATABASE - TEMPORARY LOCAL CONFIGURATION
# ============================================================


DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ["DB_NAME"],
        "USER": os.environ["DB_USER"],
        "PASSWORD": os.environ["DB_PASSWORD"],
        "HOST": os.environ["DB_HOST"],
        "PORT": os.environ.get("DB_PORT", "5432"),
        "CONN_MAX_AGE": 0,
        "OPTIONS": {
            "sslmode": os.environ.get("DB_SSLMODE", "require"),
            # "sslrootcert": os.environ.get("DB_SSL_ROOT_CERT", str(BASE_DIR / "certs" / "supabase-ca.crt")),
            "connect_timeout": 10,
        },
    }
}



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

LANGUAGE_CODE = "fr"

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
# 13. CUSTOM USER MODEL
# ============================================================

AUTH_USER_MODEL = "accounts.User"


# ============================================================
# 12. DJANGO REST FRAMEWORK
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
# 13. SUPABASE JWT AUTHENTICATION
# ============================================================

# URL de base Supabase (ex: https://xxx.supabase.co)
SUPABASE_URL = os.environ["SUPABASE_URL"]

# Issuer JWT (ex: https://xxx.supabase.co/auth/v1)
SUPABASE_JWT_ISSUER = os.environ["SUPABASE_JWT_ISSUER"]

# Audience JWT (ex: authenticated)
SUPABASE_JWT_AUDIENCE = os.environ["SUPABASE_JWT_AUDIENCE"]

# Algorithme JWT (seul ES256 supporté)
SUPABASE_JWT_ALGORITHM = "ES256"

# URL JWKS (ex: https://xxx.supabase.co/auth/v1/.well-known/jwks.json)
SUPABASE_JWKS_URL = os.environ["SUPABASE_JWKS_URL"]

# Tolérance d'horloge en secondes (max 30)
SUPABASE_JWT_CLOCK_TOLERANCE = 30

# Taille maximale du token en octets (8KB)
SUPABASE_JWT_MAX_TOKEN_SIZE = 8192

# TTL du cache JWKS en secondes (5 minutes)
SUPABASE_JWKS_CACHE_TTL = 300

# Timeout réseau pour fetch JWKS en secondes
SUPABASE_JWKS_NETWORK_TIMEOUT = 5

# E-QUIZ SHARED CORS
from config.cors_settings import configure_cors as _configure_cors

_configure_cors(globals())
del _configure_cors

# E-QUIZ REAL ACCOUNT PROVISIONING
# Privileged credentials remain server-side only.

EQUIZ_SUPABASE_SECRET_KEY = os.environ.get(
    "EQUIZ_SUPABASE_SECRET_KEY", ""
)

EQUIZ_CREATION_ENABLED = (
    os.environ.get("EQUIZ_CREATION_ENABLED", "").lower() == "true"
    and SUPABASE_URL == "https://iltbddstadjeokiglvyw.supabase.co"
    and EQUIZ_SUPABASE_SECRET_KEY.startswith("sb_secret_")
)


LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler", "stream": "ext://sys.stdout"}},
    "loggers": {"django.request": {"handlers": ["console"], "level": "ERROR", "propagate": False}},
}
