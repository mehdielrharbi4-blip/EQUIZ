"""Server-only direct Supabase account creation; no email or invitation."""
import json
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError
from uuid import UUID

from django.conf import settings


class CreationUncertain(Exception):
    """A creation could not be confirmed; do not adopt or retry automatically."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def creation_enabled():
    if getattr(settings, "SUPABASE_AUTH_MOCK", False):
        return False
    if getattr(settings, "EQUIZ_CREATION_ENABLED", False) is not True:
        return False
    key = getattr(settings, "EQUIZ_SUPABASE_SECRET_KEY", "")
    base = urlsplit(getattr(settings, "SUPABASE_URL", ""))
    return (isinstance(key, str) and key.startswith("sb_secret_") and
            base.scheme == "https" and bool(base.hostname) and
            base.hostname.endswith(".supabase.co") and base.netloc == base.hostname and
            base.path in ("", "/") and not base.query and not base.fragment)


def create_identity(*, email, password, reservation_id):
    if not creation_enabled():
        raise CreationUncertain()
    url = settings.SUPABASE_URL.rstrip("/") + "/auth/v1/admin/users"
    request = Request(url, data=json.dumps({
        "email": email, "password": password, "email_confirm": True,
        "app_metadata": {"equiz_creation_id": str(reservation_id)},
    }).encode("utf-8"), method="POST", headers={
        "apikey": settings.EQUIZ_SUPABASE_SECRET_KEY,
        "Content-Type": "application/json", "Accept": "application/json",
    })
    try:
        with build_opener(NoRedirect()).open(request, timeout=10) as response:
            raw = response.read(65537)
            if not 200 <= response.status < 300 or len(raw) > 65536:
                raise CreationUncertain()
        user = json.loads(raw)
        if not isinstance(user, dict) or user.get("email", "").lower() != email:
            raise CreationUncertain()
        metadata = user.get("app_metadata")
        if (not isinstance(metadata, dict) or metadata.get("equiz_creation_id") != str(reservation_id)
                or not user.get("email_confirmed_at")):
            raise CreationUncertain()
        uid = UUID(user["id"])
        if uid.int == 0:
            raise CreationUncertain()
        return uid
    except (URLError, OSError, ValueError, TypeError, KeyError, AttributeError):
        raise CreationUncertain() from None


def reset_identity_password(*, uid, email, password):
    """Update only the known linked identity; never expose provider error bodies."""
    if not creation_enabled():
        raise CreationUncertain()
    try:
        uid = UUID(str(uid))
        if uid.int == 0:
            raise CreationUncertain()
        request = Request(settings.SUPABASE_URL.rstrip("/") + "/auth/v1/admin/users/" + str(uid),
                          data=json.dumps({"password": password}).encode("utf-8"),
                          method="PUT", headers={"apikey": settings.EQUIZ_SUPABASE_SECRET_KEY,
                          "Content-Type": "application/json", "Accept": "application/json"})
        with build_opener(NoRedirect()).open(request, timeout=10) as response:
            raw = response.read(65537)
            if not 200 <= response.status < 300 or len(raw) > 65536:
                raise CreationUncertain()
        user = json.loads(raw)
        if UUID(user["id"]) != uid or user["email"].lower() != email.lower():
            raise CreationUncertain()
    except (URLError, OSError, ValueError, TypeError, KeyError, AttributeError):
        raise CreationUncertain() from None



def delete_identity(*, uid, email):
    """Delete only a verified linked Auth identity; never delete by email."""
    if not creation_enabled():
        raise CreationUncertain()
    try:
        uid = UUID(str(uid))
        if uid.int == 0:
            raise CreationUncertain()
        url = settings.SUPABASE_URL.rstrip("/") + "/auth/v1/admin/users/" + str(uid)
        headers = {"apikey": settings.EQUIZ_SUPABASE_SECRET_KEY, "Accept": "application/json", "Content-Type": "application/json"}
        opener = build_opener(NoRedirect())
        try:
            with opener.open(Request(url, headers=headers, method="GET"), timeout=10) as response:
                raw = response.read(65537)
                if response.status != 200 or len(raw) > 65536:
                    raise CreationUncertain()
        except HTTPError as error:
            # Only an explicit provider user-not-found is safe to reconcile.
            if error.code == 404 and json.loads(error.read(65537)).get("error_code") == "user_not_found":
                return
            raise CreationUncertain() from None
        user = json.loads(raw)
        if UUID(user["id"]) != uid or user["email"].lower() != email.lower():
            raise CreationUncertain()
        with opener.open(Request(url, headers=headers, method="DELETE"), timeout=10) as response:
            if not 200 <= response.status < 300:
                raise CreationUncertain()
    except (URLError, OSError, ValueError, TypeError, KeyError, AttributeError):
        raise CreationUncertain() from None
