"""Offline-only tests. Cannot connect to a production database."""
SECRET_KEY='isolated-fast-tests-only-not-a-production-secret'
INSTALLED_APPS=['django.contrib.auth','django.contrib.contenttypes','rest_framework','accounts','academics']
DATABASES={'default':{'ENGINE':'django.db.backends.sqlite3','NAME':':memory:'}}
AUTH_USER_MODEL='accounts.User'
USE_TZ=True
DEFAULT_AUTO_FIELD='django.db.models.BigAutoField'
ROOT_URLCONF='config.fast_test_urls'
REST_FRAMEWORK={'DEFAULT_AUTHENTICATION_CLASSES':[]}
PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher']
LANGUAGE_CODE='fr'
