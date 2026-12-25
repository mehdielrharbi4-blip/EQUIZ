"""Recovery run by wsgi/asgi only, so that management commands never fail running jobs."""
import logging

from django.db import connection

logger = logging.getLogger(__name__)


def recover_stale_work() -> None:
    from .jobs import fail_stale_jobs
    try:
        fail_stale_jobs()
    except Exception:  # an unreachable database must not prevent the server from starting
        logger.exception("Reprise des générations interrompues impossible")
    finally:
        connection.close()
