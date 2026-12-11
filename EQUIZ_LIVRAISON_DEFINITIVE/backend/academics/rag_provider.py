"""GroqCloud HTTPS adapter; no extra SDK, tools, or local model required."""
import json
import logging
import math
import os
import re
import threading
import time
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from .catalog import QUESTION_TYPES

MODEL = "openai/gpt-oss-120b"
URL = "https://api.groq.com/openai/v1/chat/completions"
KEY_ENV = "EQUIZ_GROQ_API_KEY"
USER_AGENT = "EQUIZ/1.0"
logger = logging.getLogger(__name__)
# A single process shares its provider quota across requests. Groq remains authoritative.
_transport_lock = threading.Lock()
_quota = {"remaining": None, "limit": None, "reset_at": 0.0}
MAX_WAIT = 90



class GenerationError(Exception):
    def __init__(self, code, status, upstream_status=None, upstream_detail=None, retry_after=None):
        self.code = code
        self.status = status
        self.upstream_status = upstream_status
        self.upstream_detail = upstream_detail
        self.retry_after = retry_after
        super().__init__(code)


def model_name():
    return MODEL if os.environ.get(KEY_ENV, "").strip() else ""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def schema_object(**fields):
    return {"type": "object", "properties": fields, "required": list(fields),
            "additionalProperties": False}


def array_of(item):
    return {"type": "array", "items": item}


def response_schema(task):
    text = {"type": "string"}
    letters = array_of({"type": "string", "enum": ["A", "B", "C", "D"]})
    if "slots" in task and "passages" in task:
        row = schema_object(stem=text, choices=array_of(text), correct=letters,
                            passage={"type": "string", "enum": list(task["passages"])})
        name, schema = "course_questions", schema_object(insufficient={"type": "boolean"}, questions=array_of(row))
    elif "items" in task:
        row = schema_object(supported={"type": "boolean"}, language_ok={"type": "boolean"}, correct=letters, explanations=array_of(text),
                            orientation={"type": "string", "enum": [*QUESTION_TYPES, "other"]})
        name, schema = "course_review", schema_object(verdicts=array_of(row))
    else:
        return {"type": "json_object"}
    return {"type": "json_schema", "json_schema": {"name": name, "strict": True, "schema": schema}}


def completion_budget(task):
    """Bound output by the number of requested items; includes reasoning tokens."""
    if "slots" in task and "passages" in task:
        return 768 + 512 * min(3, max(1, len(task["slots"])))
    if "items" in task:
        return 512 + 320 * min(3, max(1, len(task["items"])))
    return 1024


def numeric_header(headers, name):
    """Only return finite nonnegative numbers; never log arbitrary header text."""
    try:
        raw = headers.get(name, "") if headers else ""
        if not isinstance(raw, (str, int, float)) or isinstance(raw, bool):
            return None
        value = float(raw)
        return value if math.isfinite(value) and 0 <= value <= 1e9 else None
    except (TypeError, ValueError):
        return None


def ask_model(instructions, task):
    if not model_name():
        raise GenerationError("GENERATOR_UNCONFIGURED", 503)
    # Avoid repeating identical source excerpts in a review request.
    if "items" in task and isinstance(task["items"], list) and all(
            isinstance(item, dict) and isinstance(item.get("excerpt"), str) for item in task["items"]):
        excerpts = {}
        items = []
        for item in task["items"]:
            excerpt = item["excerpt"]
            if excerpt not in excerpts:
                excerpts[excerpt] = f"P{len(excerpts)+1}"
            items.append({**{k: v for k, v in item.items() if k != "excerpt"}, "passage": excerpts[excerpt]})
        task = {**task, "items": items, "excerpts": {v: k for k, v in excerpts.items()}}
        instructions += " Resolve each item's passage ID using the excerpts map."
    payload = {
        "model": MODEL, "stream": False,
        "response_format": response_schema(task),
        "temperature": 0.2, "reasoning_effort": "low",
        "max_completion_tokens": completion_budget(task),
        "messages": [
            {"role": "system", "content": instructions + "\nReturn a JSON object only."},
            {"role": "user", "content": json.dumps(task, ensure_ascii=False)},
        ],
    }
    reply = cloud_request(payload, 262144)
    try:
        choice = reply["choices"][0]
        if choice["finish_reason"] == "length":
            raise GenerationError("GENERATOR_TRUNCATED", 502)
        if choice["finish_reason"] != "stop":
            raise ValueError()
        data = json.loads(choice["message"]["content"])
        if not isinstance(data, dict):
            raise ValueError()
        return data
    except (ValueError, KeyError, TypeError, IndexError, RecursionError):
        raise GenerationError("GENERATOR_INVALID_OUTPUT", 502, upstream_detail="RESPONSE_JSON") from None


def reset_seconds(raw):
    """Groq sends durations such as 7.66s or 1m2s, not epoch timestamps."""
    if not isinstance(raw, str) or len(raw) > 40:
        return None
    match = re.fullmatch(r"(?:(\d+)h)?(?:(\d+)m)?(?:(\d+(?:\.\d+)?)s)?", raw.strip())
    if not match or not any(match.groups()):
        return None
    h, m, sec = (float(v or 0) for v in match.groups())
    return h*3600 + m*60 + sec


def estimate_tokens(payload):
    # Planning estimate, not an exact tokenizer. Includes schema and completion allowance.
    compact = json.dumps({k: payload.get(k) for k in ("messages", "response_format")}, ensure_ascii=False)
    return math.ceil(len(compact.encode("utf-8")) / 3) + 256 + int(payload.get("max_completion_tokens", 0))


def remember_quota(headers):
    remaining = numeric_header(headers, "x-ratelimit-remaining-tokens")
    limit = numeric_header(headers, "x-ratelimit-limit-tokens")
    reset = reset_seconds(headers.get("x-ratelimit-reset-tokens")) if headers else None
    if remaining is None or reset is None:
        return
    _quota.update(remaining=remaining, limit=limit, reset_at=time.monotonic()+reset)


def pace(payload):
    remaining = _quota["remaining"]
    limit = _quota["limit"]
    seconds = _quota["reset_at"] - time.monotonic()
    estimate = estimate_tokens(payload)
    if (remaining is not None and estimate > remaining and seconds > 0
            and seconds <= MAX_WAIT and (limit is None or estimate <= limit)):
        logger.warning("Groq pacing: wait_seconds=%.1f remaining_TPM=%s estimated_request_tokens=%d", seconds, remaining, estimate)
        time.sleep(seconds + 0.25)
        _quota.update(remaining=None, limit=None, reset_at=0.0)


def quota_reason(headers, error_body):
    """Only emit fixed categories; never expose or log Groq's raw response."""
    if numeric_header(headers, "x-ratelimit-remaining-requests") == 0:
        return "QUOTA_DAILY_REQUESTS"
    message = ""
    try:
        obj = json.loads(error_body)
        if isinstance(obj, dict) and isinstance(obj.get("error"), dict):
            raw = obj["error"].get("message")
            if isinstance(raw, str):
                message = raw.casefold()
    except (ValueError, TypeError, RecursionError):
        pass
    if "tokens per day" in message or "(tpd)" in message or "requests per day" in message or "(rpd)" in message:
        return "QUOTA_DAILY_TOKENS" if "tokens per day" in message or "(tpd)" in message else "QUOTA_DAILY_REQUESTS"
    match = re.search(r"limit\s*[:=]?\s*([\d,]{1,16}).*?requested\s*[:=]?\s*([\d,]{1,16})", message, re.S)
    if match and all(v.replace(",", "").isdigit() for v in match.groups()) and int(match[2].replace(",", "")) > int(match[1].replace(",", "")):
        return "QUOTA_REQUEST_TOO_LARGE"
    if "tokens per minute" in message or "(tpm)" in message:
        return "QUOTA_MINUTE_TOKENS"
    if "requests per minute" in message or "(rpm)" in message:
        return "QUOTA_MINUTE_REQUESTS"
    return "QUOTA_UNKNOWN"


def cloud_request(payload, limit):
    with _transport_lock:
        return _cloud_request(payload, limit)


def _cloud_request(payload, limit):
    key = os.environ.get(KEY_ENV, "").strip()
    if not key or not key.isascii() or any(ord(c) < 33 or ord(c) > 126 for c in key):
        raise GenerationError("GENERATOR_UNCONFIGURED", 503)
    req = Request(URL, data=json.dumps(payload).encode("utf-8"),
                  headers={"Content-Type": "application/json", "Accept": "application/json",
                           "User-Agent": USER_AGENT, "Authorization": "Bearer " + key})
    # Do not forward a key to a redirected or proxy-selected host.
    opener = build_opener(ProxyHandler({}), NoRedirect())
    pace(payload)
    for attempt in range(2):
        try:
            with opener.open(req, timeout=90) as response:
                raw = response.read(limit + 1)
                remember_quota(getattr(response, "headers", None))
            break
        except HTTPError as exc:
            status = exc.code
            # Only report fixed diagnostic categories, never response bodies or credentials.
            detail = None
            if status in (401, 403):
                content_type = exc.headers.get("Content-Type", "").lower() if exc.headers else ""
                if "json" in content_type:
                    detail = "API_JSON_REFUSAL"
                elif "html" in content_type:
                    detail = "HTML_REFUSAL"
                else:
                    detail = "UNKNOWN_REFUSAL"
            if status == 429:
                try:
                    error_body = exc.read(16384) if exc.fp is not None else b""
                except (OSError, ValueError, HTTPException):
                    error_body = b""
                pause = numeric_header(exc.headers, "Retry-After")
                remaining_tpm = numeric_header(exc.headers, "x-ratelimit-remaining-tokens")
                remaining_rpd = numeric_header(exc.headers, "x-ratelimit-remaining-requests")
                reason = quota_reason(exc.headers, error_body)
                remember_quota(exc.headers)
                exc.close()
                if pause is None and reason == "QUOTA_MINUTE_TOKENS":
                    pause = reset_seconds(exc.headers.get("x-ratelimit-reset-tokens")) if exc.headers else None
                logger.warning("Groq HTTP 429: reason=%s retry_after_seconds=%s remaining_TPM=%s remaining_RPD=%s estimated_request_tokens=%d output_cap=%s",
                               reason, pause, remaining_tpm, remaining_rpd, estimate_tokens(payload), payload.get("max_completion_tokens"))
                permanent = reason in {"QUOTA_DAILY_REQUESTS", "QUOTA_DAILY_TOKENS", "QUOTA_REQUEST_TOO_LARGE"}
                if attempt == 0 and not permanent and pause is not None and 0 <= pause <= MAX_WAIT:
                    time.sleep(max(1.0, pause))
                    _quota.update(remaining=None, limit=None, reset_at=0.0)
                    continue
                retry_after = math.ceil(pause) if pause is not None and pause <= 86400 else None
                raise GenerationError("GENERATOR_RATE_LIMITED", 429, status, reason, retry_after) from None
            exc.close()
            if status in (401, 403):
                raise GenerationError("GENERATOR_UNCONFIGURED", 503, status, detail) from None
            if status in (400, 422):
                raise GenerationError("GENERATOR_PROVIDER_REJECTED", 502, status) from None
            raise GenerationError("GENERATOR_UNAVAILABLE", 503, status) from None
        except (URLError, OSError, ValueError, HTTPException):
            raise GenerationError("GENERATOR_UNAVAILABLE", 503) from None
    try:
        if len(raw) > limit:
            raise ValueError()
        reply = json.loads(raw)
        if not isinstance(reply, dict):
            raise ValueError()
        usage = reply.get("usage")
        if isinstance(usage, dict):
            counts = tuple(usage.get(k) for k in ("prompt_tokens", "completion_tokens", "total_tokens"))
            if all(type(n) is int and 0 <= n <= 10**9 for n in counts):
                logger.warning("Groq tokens: input=%s output=%s total=%s", *counts)
        return reply
    except (ValueError, TypeError, RecursionError):
        raise GenerationError("GENERATOR_INVALID_OUTPUT", 502, upstream_detail="RESPONSE_JSON") from None
