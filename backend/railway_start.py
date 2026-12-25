import os
import sys

os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings_railway"

import django
django.setup()

from django.db import connection

with connection.cursor() as cursor:
    cursor.execute("SELECT 1")
    assert cursor.fetchone()[0] == 1

connection.close()

print("SUPABASE DATABASE CONNECTION OK", flush=True)

port = os.environ.get("PORT", "8000")

os.execv(sys.executable, [
    sys.executable,
    "-m", "gunicorn",
    "config.wsgi:application",
    "--bind", "0.0.0.0:" + port,
    "--workers", "1",
    "--worker-class", "gthread",
    "--threads", "4",
    "--timeout", "600",
])
