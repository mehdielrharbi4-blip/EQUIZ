"""Worker-only retry policy. No global duration cap for renewable quotas."""
import logging
import math
import time

logger = logging.getLogger(__name__)


def request_with_retry(provider, text, *, error_type=None, sleep=time.sleep, check_session=lambda: None):
    if error_type is None:
        from .rag_provider import GenerationError
        error_type = GenerationError
    transient = 0
    quota_attempt = 0
    while True:
        check_session()
        try:
            result = provider(text)
        except error_type as exc:
            detail = getattr(exc, 'upstream_detail', None)
            status = getattr(exc, 'upstream_status', None)
            if exc.code == 'GENERATOR_RATE_LIMITED' and detail != 'QUOTA_REQUEST_TOO_LARGE':
                quota_attempt += 1
                hinted = getattr(exc, 'retry_after', None)
                if isinstance(hinted, (int, float)) and not isinstance(hinted, bool) and math.isfinite(hinted) and hinted > 0:
                    delay = max(1, hinted)
                elif detail in ('QUOTA_DAILY_REQUESTS', 'QUOTA_DAILY_TOKENS'):
                    delay = 3600
                else:
                    delay = min(900, 60 * 2 ** min(quota_attempt - 1, 4))
                logger.warning('Course analysis quota: retry in %.0f s', delay)
            elif exc.code == 'GENERATOR_UNAVAILABLE' and (status is None or status >= 500 or status == 408):
                transient += 1
                if transient > 3:
                    raise
                delay = 10 * 2 ** (transient - 1)
                logger.warning('Course analysis transport: retry in %d s', delay)
            else:
                raise
            # Split long sleeps so loss of the database session is noticed promptly.
            while delay > 0:
                step = min(30, delay)
                sleep(step)
                delay -= step
                check_session()
            continue
        check_session()
        return result
