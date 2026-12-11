"""Cancellation scoped to a single background generation, never global."""
from contextvars import ContextVar
import subprocess

current_cancel = ContextVar("generation_cancel", default=None)

class GenerationCancelled(Exception):
    pass


def run_worker(args, *, raw, cwd, env, cancel=None):
    if cancel is None:
        return subprocess.run(args, input=raw, capture_output=True, cwd=cwd, env=env)
    if cancel.is_set():
        raise GenerationCancelled()
    # communicate drains both pipes, even if the child writes a large response.
    with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, cwd=cwd, env=env) as child:
        try:
            first = True
            while True:
                if cancel.is_set():
                    raise GenerationCancelled()
                try:
                    stdout, stderr = child.communicate(input=raw if first else None, timeout=0.25)
                    if cancel.is_set():
                        raise GenerationCancelled()
                    return subprocess.CompletedProcess(args, child.returncode, stdout, stderr)
                except subprocess.TimeoutExpired:
                    first = False
        finally:
            if child.poll() is None:
                child.kill()
                child.communicate()
