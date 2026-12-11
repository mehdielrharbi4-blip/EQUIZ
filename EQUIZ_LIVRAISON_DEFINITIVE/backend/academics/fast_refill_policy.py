"""Pure sizing rules; target is a durable minimum, not an attempt limit."""
from math import ceil

BASELINE = 60
QUIZ_SIZE = 10


def refill_targets(counts, unseen):
    """Target per source when fewer than ten unseen remain after selection.

    All records stay available to other learners. Concurrent identical requests
    can be combined using max(existing_target, requested_target).
    """
    if not counts or unseen >= QUIZ_SIZE:
        return {}
    increment = ceil((QUIZ_SIZE - max(0, unseen)) / len(counts))
    return {doc: max(BASELINE, count + increment) for doc, count in counts.items()}
