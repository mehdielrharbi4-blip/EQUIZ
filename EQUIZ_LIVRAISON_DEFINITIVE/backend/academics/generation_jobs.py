"""Short-lived, session-bound jobs for the single Gunicorn process.

No question, answer, lease or token is persisted by this transport.
Running jobs never expire; only unclaimed results and terminal metadata do.
"""
from dataclasses import dataclass, field
from .generation_cancel import current_cancel, GenerationCancelled
from threading import RLock, Thread, Event
from time import monotonic
from typing import Any
import logging

log = logging.getLogger(__name__)


@dataclass
class Job:
    key: tuple
    config: dict
    state: str = 'running'
    result: Any = None
    status: int = 202
    body: Any = None
    updated: float = 0
    cancel_event: Event = field(default_factory=Event)


class GenerationJobs:
    def __init__(self, gate, *, ttl=1800, limit=128, clock=monotonic, spawn=None):
        self.gate = gate
        self.ttl, self.limit, self.clock = ttl, limit, clock
        self.lock = RLock()
        self.jobs = {}
        self.spawn = spawn or (lambda fn: Thread(target=fn, daemon=True, name='equiz-generation').start())

    def _prune(self):
        now = self.clock()
        for key, job in list(self.jobs.items()):
            if job.state not in ('running', 'claiming', 'cancelling') and now - job.updated >= self.ttl:
                del self.jobs[key]

    @staticmethod
    def _response(job):
        if job.state == 'cancelled':
            return 200, {'state': 'cancelled'}
        if job.state == 'failed':
            return job.status, job.body
        if job.state == 'claimed':
            return 409, {'code': 'GENERATION_ALREADY_CLAIMED'}
        return 202, {'state': job.state}

    def start(self, key, config, prepare):
        with self.lock:
            self._prune()
            existing = self.jobs.get(key)
            if existing:
                if existing.config != config:
                    return 409, {'code': 'GENERATION_CONFIGURATION_CHANGED'}
                return self._response(existing)
            owner = key[0]
            refusal = self.gate.enter(owner)
            if refusal:
                return 503, {'code': refusal, 'retry_after': 15}
            if len(self.jobs) >= self.limit:
                self.gate.leave(owner)
                return 503, {'code': 'GENERATOR_CAPACITY', 'retry_after': 15}
            job = Job(key, config, updated=self.clock())
            # A deliberate new launch supersedes an unclaimed previous result.
            for other in self.jobs.values():
                if other.key[0] == owner and other.state == 'ready':
                    other.state, other.result, other.updated = 'claimed', None, self.clock()
            self.jobs[key] = job
            try:
                self.spawn(lambda: self._run(job, prepare))
            except Exception:
                self.jobs.pop(key, None)
                self.gate.leave(owner)
                log.exception('Unable to launch generation job')
                return 503, {'code': 'GENERATOR_UNAVAILABLE'}
            return self._response(job)

    def _run(self, job, prepare):
        token = current_cancel.set(job.cancel_event)
        try:
            if job.cancel_event.is_set():
                raise GenerationCancelled()
            status, body, prepared = prepare()
        except GenerationCancelled:
            status, body, prepared = 200, None, None
        except Exception:
            log.exception('Generation job failed')
            status, body, prepared = 503, {'code': 'GENERATOR_UNAVAILABLE'}, None
        finally:
            current_cancel.reset(token)
            with self.lock:
                if job.cancel_event.is_set():
                    job.state, job.result, job.body = 'cancelled', None, None
                    log.warning('Async quiz generation cancelled')
                else:
                    job.status, job.body, job.result = status, body, prepared
                    job.state = 'ready' if status == 200 else 'failed'
                job.updated = self.clock()
                self.gate.leave(job.key[0])

    def cancel(self, key):
        with self.lock:
            self._prune()
            job = self.jobs.get(key)
            if job is None:
                return 404, {'code': 'GENERATION_NOT_FOUND'}
            if job.state == 'running':
                job.cancel_event.set()
                job.state = 'cancelling'
                job.updated = self.clock()
            elif job.state in ('ready', 'failed'):
                job.cancel_event.set()
                job.state, job.result, job.body = 'cancelled', None, None
                job.updated = self.clock()
            elif job.state in ('claiming', 'claimed'):
                return 409, {'code': 'GENERATION_ALREADY_CLAIMED'}
            return self._response(job)

    def poll(self, key):
        with self.lock:
            self._prune()
            job = self.jobs.get(key)
            return self._response(job) if job else (404, {'code': 'GENERATION_NOT_FOUND'})

    def claim(self, key, issue):
        with self.lock:
            self._prune()
            job = self.jobs.get(key)
            if job is None:
                return 404, {'code': 'GENERATION_NOT_FOUND'}
            if job.state != 'ready':
                return self._response(job)
            refusal = self.gate.enter(key[0])
            if refusal:
                return 503, {'code': refusal, 'retry_after': 15}
            job.state = 'claiming'
        try:
            return issue(job.config, job.result)
        except Exception:
            log.exception('Generation claim failed')
            return 503, {'code': 'GENERATOR_UNAVAILABLE'}
        finally:
            with self.lock:
                job.state, job.result, job.body, job.updated = 'claimed', None, None, self.clock()
                self.gate.leave(key[0])
