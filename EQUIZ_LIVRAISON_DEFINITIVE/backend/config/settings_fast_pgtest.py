"""Fixed local-only PostgreSQL; never imports deployment settings or secrets."""
from .settings_fast_test import *
DATABASES={'default':{'ENGINE':'django.db.backends.postgresql','HOST':'127.0.0.1','PORT':'55439',
    'NAME':'equiz_fast_test','USER':'postgres','PASSWORD':'fast-local-test-only',
    'OPTIONS':{'connect_timeout':5,'sslmode':'disable'},'TEST':{'NAME':'test_equiz_fast_test'}}}

SUPABASE_AUTH_MOCK = True
SUPABASE_URL = 'https://test.supabase.co'
EQUIZ_CREATION_ENABLED = False
EQUIZ_SUPABASE_SECRET_KEY = ''
REST_FRAMEWORK = {'DEFAULT_AUTHENTICATION_CLASSES': ['accounts.authentication.SupabaseJWTAuthentication'], 'DEFAULT_PERMISSION_CLASSES':['accounts.permissions.RolePermission'], 'UNAUTHENTICATED_USER':None, 'EXCEPTION_HANDLER':'accounts.exception_handlers.custom_exception_handler'}
