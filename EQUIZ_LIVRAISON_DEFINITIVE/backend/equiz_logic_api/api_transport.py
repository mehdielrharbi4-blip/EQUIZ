"""Inference adapter only. Original pedagogical and scientific logic remains unchanged."""
import json
import os
import threading
import time
from collections import Counter

import httpx
from simple import Invalid, WorkerFailure
from engine import SYSTEM
from gpu import schema, parse_output, token_limit

AUTHOR_MODEL = 'qwen/qwen3.8-27b'
JUDGE_MODEL = 'openai/gpt-oss-120b'
GROQ_URL = 'https://api.groq.com/openai/v1/chat/completions'
ROUTER_URL = 'https://openrouter.ai/api/v1/chat/completions'


class SafeJournal:
    """Count timing only: never persist the course, prompts, keys or model output."""
    def __init__(self):
        self.lock = threading.Lock()
        self.calls = Counter()
        self.busy = Counter()

    def write(self, kind, **data):
        if kind == 'model_calls':
            with self.lock:
                lane = str(data['gpu'])
                self.calls[lane] += 1
                start, end = data['interval']
                self.busy[lane] += end - start

    def timing(self):
        with self.lock:
            return {'calls_by_role': dict(self.calls), 'busy_s': dict(self.busy)}


class APIError(WorkerFailure):
    def __init__(self, status, reason='API_UNAVAILABLE'):
        self.status = status
        self.reason = reason
        super().__init__(reason + ':' + str(status))


def request_json(client, url, key, body, deadline, sleep=time.sleep):
    """At most two retries, only short explicit Retry-After, no quota evasion."""
    for attempt in range(3):
        if time.monotonic() >= deadline:
            raise APIError(503, 'API_DEADLINE')
        try:
            r = client.post(url, headers={'Authorization': 'Bearer ' + key}, json=body)
        except httpx.HTTPError as exc:
            raise APIError(503, 'API_NETWORK') from exc
        status = r.status_code
        if status == 200:
            try:
                data = r.json()
                if not isinstance(data, dict):
                    raise ValueError('not object')
                if data.get('error'):
                    raise APIError(503, 'API_PROVIDER_ERROR')
                return data
            except ValueError as exc:
                raise APIError(502, 'API_RESPONSE_JSON') from exc
        if status == 429:
            # Inspect the response without logging text that might contain private data.
            detail = r.text.lower()
            if 'per day' in detail or 'daily' in detail or 'tokens per day' in detail or 'requests per day' in detail:
                reason = 'QUOTA_DAILY_TOKENS' if 'token' in detail else 'QUOTA_DAILY_REQUESTS'
                raise APIError(429, reason)
            try:
                retry = float(r.headers.get('retry-after', 'nan'))
            except ValueError:
                retry = -1
            if attempt < 2 and 0 <= retry <= 60 and time.monotonic() + retry + 1 < deadline:
                sleep(max(1, retry))
                continue
            raise APIError(429, 'QUOTA_UNKNOWN')
        if status in (500, 502, 503, 504) and attempt < 2 and time.monotonic() + 4 < deadline:
            sleep(2 ** (attempt + 1))
            continue
        raise APIError(status, 'API_HTTP_' + str(status))
    raise APIError(503)


class APIWorker:
    def __init__(self, lane, model, journal, seed, deadline, client=None):
        if (lane, model) not in ((0, AUTHOR_MODEL), (1, JUDGE_MODEL)):
            raise ValueError('fixed independent role/model mapping required')
        self.lane, self.model, self.journal = lane, model, journal
        self.deadline, self.seed, self.count = deadline, seed, 0
        self.key = os.environ.get('EQUIZ_GROQ_API_KEY', '')
        if not self.key:
            raise APIError(401, 'API_KEY_MISSING')
        self.client = client or httpx.Client(timeout=httpx.Timeout(45, connect=12), follow_redirects=False)
        self.owns_client = client is None

    def ask(self, task, instruction, payload, fields, temperature=.35):
        self.count += 1
        spec = schema(fields)
        messages = [{'role':'system', 'content':SYSTEM}, {'role':'user', 'content':instruction + '\nReturn JSON conforming to this schema:\n' + json.dumps(spec, ensure_ascii=False) + '\nDATA JSON:\n' + json.dumps(payload, ensure_ascii=False)}]
        limit = token_limit(task, fields, payload)
        body = {'model':self.model, 'messages':messages, 'temperature':temperature, 'max_completion_tokens':limit + (1300 if self.lane else 500), 'response_format':{'type':'json_object'}, 'stream':False}
        if self.lane == 1:
            body.update(reasoning_effort='medium', include_reasoning=False)
        else:
            body.update(reasoning_effort='none', reasoning_format='hidden')
        start = time.monotonic()
        try:
            response = request_json(self.client, GROQ_URL, self.key, body, self.deadline)
            try:
                choice = response['choices'][0]
                raw = choice['message']['content']
            except (KeyError, IndexError, TypeError) as exc:
                raise Invalid('invalid API response shape') from exc
            if choice.get('finish_reason') != 'stop' or not isinstance(raw, str) or not raw.strip():
                raise Invalid('truncated model JSON' if choice.get('finish_reason') == 'length' else 'invalid model content')
            try:
                return parse_output(raw, fields)
            except (ValueError, TypeError) as exc:
                raise Invalid('invalid structured output') from exc
        finally:
            self.journal.write('model_calls', gpu=self.lane, interval=[start,time.monotonic()])

    def close(self):
        if self.owns_client:
            self.client.close()


def probe_router(key):
    # Only a synthetic request via the explicitly free router, never course material.
    with httpx.Client(timeout=30, follow_redirects=False) as client:
        data = request_json(client, ROUTER_URL, key, {'model':'openrouter/free','messages':[{'role':'user','content':'Compute 120 / 10. Return only 12.'}],'max_tokens':32,'stream':False}, time.monotonic()+50)
    answer = data['choices'][0]['message']['content']
    return data.get('model','unknown'), isinstance(answer,str) and answer.strip() == '12'
