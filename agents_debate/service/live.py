"""What one API process shares between live readers (design 10 section 6; rulings B12, B14).

``HUB`` holds one ``LISTEN ad_events`` connection for the whole process. A wake-up carries the
debate id only; a reader always reads the rows from the table, so a lost wake-up costs a read
and never an event. The hub also knows who has a stream open (presence) and counts readers:
50 per debate and 5 per user, streams and waiting long polls together. ``LIMITS`` is the
per-credential rate limit on the routes a client calls in a loop.

shortcut: presence and the counts live in one process; move them to a table when a second API
process is added.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import math
import os
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

from ..errors import ApiError

logger = logging.getLogger(__name__)

PER_DEBATE, PER_USER = 50, 5  # readers (design 12 section 4)
RETRY_S = 30  # a reader refused for the count waits this long before it tries again
KEEPALIVE_S, RELISTEN_S = 30.0, 5.0
#: Calls a minute per credential (design 12 section 4). ``events.list`` covers the stream form.
RATES = {
    "events.list": 60, "turns.next": 30, "turns.submit": 20, "turns.decline": 20,
    "interventions.post": 10,
}  # fmt: skip
WINDOWS_MAX = 10_000


class Full(Exception):
    """The debate or the user has as many readers as allowed."""


class Waiter:
    """One reader's wake-up: a ``threading.Event``, or an ``asyncio.Event`` on its own loop."""

    def __init__(self, debate_id: str, user_id: str, person: dict | None, loop: Any = None) -> None:
        self.debate_id, self.user_id, self.person, self.loop = debate_id, user_id, person, loop
        self.event: Any = asyncio.Event() if loop is not None else threading.Event()

    def wake(self) -> None:
        if self.loop is None:
            self.event.set()
            return
        try:
            self.loop.call_soon_threadsafe(self.event.set)
        except RuntimeError:  # the reader's loop is closed: it has gone
            pass


class Hub:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._readers: dict[str, set[Waiter]] = {}
        self._listener: threading.Thread | None = None

    def join(
        self, debate_id: str, user_id: str, person: dict | None = None, loop: Any = None
    ) -> Waiter:
        """A new reader; ``person`` puts it in the room's presence. Raises :class:`Full`."""
        with self._lock:
            mine = sum(w.user_id == user_id for ws in self._readers.values() for w in ws)
            here = self._readers.get(debate_id, set())
            if len(here) >= PER_DEBATE or mine >= PER_USER:
                raise Full
            waiter = Waiter(debate_id, user_id, person, loop)
            self._readers[debate_id] = here | {waiter}
            if self._listener is None or not self._listener.is_alive():
                self._listener = threading.Thread(target=self._listen, daemon=True)
                self._listener.start()
        if person is not None:
            self.wake(debate_id)  # presence changed
        return waiter

    def leave(self, waiter: Waiter) -> None:
        with self._lock:
            here = self._readers.get(waiter.debate_id, set()) - {waiter}
            if here:
                self._readers[waiter.debate_id] = here
            else:
                self._readers.pop(waiter.debate_id, None)
        if waiter.person is not None:
            self.wake(waiter.debate_id)

    @contextmanager
    def watching(self, debate_id: str, user_id: str) -> Iterator[Any]:
        """A long poll's wake-up event, counted as a reader while it waits."""
        try:
            waiter = self.join(debate_id, user_id)
        except Full:
            raise ApiError("RATE_LIMITED", {"retry_after": RETRY_S}) from None
        try:
            yield waiter.event
        finally:
            self.leave(waiter)

    def presence(self, debate_id: str) -> list[dict]:
        """Who has a stream open; a person in two tabs counts once."""
        with self._lock:
            people = {w.user_id: w.person for w in self._readers.get(debate_id, ()) if w.person}
        return [people[user] for user in sorted(people)]

    def wake(self, debate_id: str | None = None) -> None:
        """Wake the readers of one debate, or every reader."""
        with self._lock:
            groups = [self._readers.get(debate_id, set())] if debate_id else self._readers.values()
            waiters = [w for group in groups for w in group]
        for waiter in waiters:
            waiter.wake()

    def _listen(self) -> None:
        import psycopg

        while True:
            dsn = os.environ.get("AD_DSN", "").strip()
            if not dsn:
                return  # no store: waits run to their deadline; the next reader tries again
            try:
                with psycopg.connect(dsn, autocommit=True, connect_timeout=5) as conn:
                    conn.execute("LISTEN ad_events")
                    self.wake()  # what was stored while nobody listened is in the table
                    while True:
                        for note in conn.notifies(timeout=KEEPALIVE_S):
                            self.wake(note.payload)
                        conn.execute("SELECT 1")  # a dead connection fails here
            except psycopg.Error as exc:
                logger.warning("event listener lost the store: %s", type(exc).__name__)
            time.sleep(RELISTEN_S)


class Limiter:
    """A fixed one-minute window per capability and credential; the raw credential is not kept."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self._windows: dict[tuple[str, str], tuple[float, int]] = {}

    def check(self, cap_id: str, bearer: str) -> None:
        per_minute = RATES.get(cap_id)
        if per_minute is None:
            return
        key = (cap_id, hashlib.sha256(bearer.encode()).hexdigest())
        now = self._clock()
        with self._lock:
            start, count = self._windows.get(key, (now, 0))
            if now - start >= 60:
                start, count = now, 0
            if count >= per_minute:
                raise ApiError("RATE_LIMITED", {"retry_after": max(1, math.ceil(start + 60 - now))})
            if len(self._windows) >= WINDOWS_MAX:  # many credentials cannot grow it forever
                self._windows = {k: v for k, v in self._windows.items() if now - v[0] < 60}
            self._windows[key] = (start, count + 1)


HUB = Hub()
LIMITS = Limiter()
