"""Private Supabase Storage, server-only secret, no public or signed URL."""
import json
from urllib.request import Request, build_opener
from urllib.error import HTTPError, URLError
from uuid import UUID
from django.conf import settings
from accounts.account_service import NoRedirect

BUCKET = "equiz-documents"
MAX_BYTES = 20 * 1024 * 1024
BASE = "https://iltbddstadjeokiglvyw.supabase.co"


class StorageError(Exception):
    pass


def storage_request(path, method="GET", payload=None, content_type=None, limit=MAX_BYTES):
    if getattr(settings, "SUPABASE_AUTH_MOCK", False):
        raise StorageError("No real storage in tests")
    key = getattr(settings, "EQUIZ_SUPABASE_SECRET_KEY", "")
    base = getattr(settings, "EQUIZ_STORAGE_BASE_URL", BASE)
    if settings.SUPABASE_URL.rstrip("/") != base or not key.startswith("sb_secret_"):
        raise StorageError("Storage configuration unavailable")
    headers = {"apikey": key, "Cache-Control": "no-store"}
    if content_type:
        headers["Content-Type"] = content_type
    if method == "POST":
        headers["x-upsert"] = "false"
    req = Request(base + "/storage/v1/" + path, data=payload, headers=headers, method=method)
    try:
        with build_opener(NoRedirect()).open(req, timeout=40) as response:
            data = response.read(limit + 1)
            if len(data) > limit:
                raise StorageError("Response too large")
            return data
    except (HTTPError, URLError, OSError) as exc:
        raise StorageError("Storage unavailable") from None


def upload(document_id, data):
    storage_request(f"object/{BUCKET}/{UUID(str(document_id))}.pdf", "POST", data, "application/pdf", 65536)


def download(document_id):
    return storage_request(f"object/authenticated/{BUCKET}/{UUID(str(document_id))}.pdf")


def ensure_bucket():
    buckets = json.loads(storage_request("bucket", limit=1024*1024))
    if not any(b.get("id") == BUCKET for b in buckets):
        payload = {"id": BUCKET, "name": BUCKET, "public": False, "file_size_limit": MAX_BYTES, "allowed_mime_types": ["application/pdf"]}
        storage_request("bucket", "POST", json.dumps(payload).encode(), "application/json", 65536)
    bucket = json.loads(storage_request(f"bucket/{BUCKET}", limit=65536))
    if (bucket.get("public") is not False or bucket.get("file_size_limit") != MAX_BYTES
            or bucket.get("allowed_mime_types") != ["application/pdf"]):
        raise StorageError("Unexpected bucket configuration; no automatic overwrite")
