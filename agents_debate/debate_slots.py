"""Process-local cap for concurrent debate runs.

Kept dependency-light so worker processes can inspect their own capacity without
importing the full orchestration and GUI dependency graph.
"""

import threading

MAX_CONCURRENT_DEBATES = 2
_DEBATE_SLOTS = threading.BoundedSemaphore(MAX_CONCURRENT_DEBATES)


def try_acquire_debate_slot() -> bool:
    """Reserve a process-local debate slot without waiting."""
    return _DEBATE_SLOTS.acquire(blocking=False)


def release_debate_slot() -> None:
    """Release a process-local debate slot after a run finishes."""
    _DEBATE_SLOTS.release()
