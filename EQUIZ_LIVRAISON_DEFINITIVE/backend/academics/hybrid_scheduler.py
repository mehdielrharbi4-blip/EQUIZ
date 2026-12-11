"""One local Django process: priority admission and fair background rotation."""
from collections import deque
from contextlib import contextmanager
from threading import Condition
from time import monotonic

LIMIT=60

class Priority:
    def __init__(self):
        self.cv=Condition();self.students=0;self.active=None
    @contextmanager
    def student(self):
        with self.cv:
            self.students+=1
            try:
                while self.active is not None:self.cv.wait()
                self.active='student'
            except BaseException:
                self.students-=1;self.cv.notify_all();raise
        try:yield
        finally:
            with self.cv:self.active=None;self.students-=1;self.cv.notify_all()
    @contextmanager
    def bank(self):
        with self.cv:
            allowed=self.active is None and not self.students
            if allowed:self.active='bank'
        try:yield allowed
        finally:
            if allowed:
                with self.cv:self.active=None;self.cv.notify_all()
    def urgent(self):
        with self.cv:return self.students>0

priority=Priority()

class Rotation:
    def __init__(self):self.queue=deque();self.delays={};self.failures={}
    def update(self,scopes):
        scopes=set(scopes);self.queue=deque(k for k in self.queue if k in scopes)
        self.queue.extend(sorted(scopes-set(self.queue)))
        self.delays={k:v for k,v in self.delays.items() if k in scopes}
        self.failures={k:v for k,v in self.failures.items() if k in scopes}
    def next(self,now):
        for _ in range(len(self.queue)):
            k=self.queue.popleft();self.queue.append(k)
            if self.delays.get(k,0)<=now:return k
        return None
    def outcome(self,k,progress,now):
        if progress:self.failures.pop(k,None);self.delays.pop(k,None)
        else:
            n=self.failures.get(k,0)+1;self.failures[k]=n
            self.delays[k]=now+min(3600,30*2**min(n-1,7))

# Only non-Groq endpoints in automatic production: Groq capacity is preserved for
# student inference and the existing Groq course analyzer. Foreground may use all.
def bank_config(config):
    allowed={'gemini','gemma26','gemma31','nemotron','router-nano','router-lightning','router-gemma26','router-gemma31'}
    return {role:{a:s for a,s in config.get(role,{}).items() if a in allowed} for role in ('author','judge')}
