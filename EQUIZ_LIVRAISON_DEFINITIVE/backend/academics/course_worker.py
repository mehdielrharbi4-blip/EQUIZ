"""Session-scoped worker loop. No HTTP request or browser owns the worker."""
import time

SESSION_LOST = 'COURSE_WORKER_SESSION_LOST'


def permanent_connection_error(exc):
    cause = exc.__cause__ or exc
    state = str(getattr(cause, 'sqlstate', '') or '')
    msg = str(exc).lower()
    return (state.startswith('28') or 'password authentication failed' in msg
            or 'certificate verify failed' in msg
            or 'certificate verification failed' in msg
            or 'no pg_hba.conf entry' in msg)


def run_worker(*, acquire, release, close, process, db_errors, report, watch,
               document=None, retry=False, sleep=time.sleep, clock=time.monotonic,
               poll_seconds=10):
    """Keep lock only while processing/draining. Fresh connection at every idle poll.

    Never reconnect inside a running job: discard the old session first, then
    acquire a fresh lock and let process_one resume from committed checkpoints.
    Unexpected exceptions propagate rather than hiding programming failures.
    """
    delay = 5
    last_idle = None
    announced = False
    while True:
        acquired = False
        lost = False
        result = None
        busy = False
        try:
            acquire_result = acquire()
            if not acquire_result:
                busy = True
                if not watch:
                    raise RuntimeError('COURSE_WORKER_BUSY')
            else:
                acquired = True
                if not announced:
                    report('WORKER_SESSION_READY')
                    announced = True
                while True:
                    result = process(document, retry)
                    delay = 5
                    if result is not None:
                        report(f'{result[0]} | {result[1]} | {result[2]}')
                        last_idle = None
                    if not watch or result is None:
                        break
        except db_errors as exc:
            lost = True
            if not watch or permanent_connection_error(exc):
                raise
            report('DB_CONNECTION_LOST: reprise depuis les passages confirmes')
        except RuntimeError as exc:
            if str(exc) != SESSION_LOST:
                raise
            lost = True
            if not watch:
                raise
            report('WORKER_SESSION_LOST: reprise depuis les passages confirmes')
        finally:
            try:
                if acquired and not lost:
                    try:
                        release()
                    except db_errors:
                        report('WORKER_RELEASE_CONNECTION_LOST')
            finally:
                try:
                    close()
                except db_errors:
                    report('WORKER_CLOSE_CONNECTION_LOST')
        if not watch:
            return result
        if lost:
            announced = False
            report(f'RECONNECT_IN: {delay}s')
            sleep(delay)
            delay = min(delay * 2, 60)
        else:
            now = clock()
            if last_idle is None or now - last_idle >= 60:
                report('WORKER_LOCK_BUSY' if busy else 'WORKER_IDLE: surveillance active')
                last_idle = now
            sleep(poll_seconds)
