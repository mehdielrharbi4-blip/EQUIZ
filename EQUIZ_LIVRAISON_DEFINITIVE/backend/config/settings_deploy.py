"""Deployment adapter. Existing authentication, CORS policy and RLS are unchanged."""
from .settings import *
import re

_domain = os.environ.get("EQUIZ_DOMAIN", "").strip().lower()
if not re.fullmatch(r"[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?\.[a-z]{2,63}", _domain):
    raise RuntimeError("EQUIZ_DOMAIN must be a public DNS hostname (no scheme or port).")
DEBUG = False
ALLOWED_HOSTS = [*ALLOWED_HOSTS, _domain]
# Caddy is the only public ingress; Django listens on loopback.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
