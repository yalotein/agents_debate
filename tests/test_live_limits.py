"""Edge limits of the live routes with no services (B12, B14; design 12 section 4).

The per-credential rate limit, the reader counts (5 per user, 50 per debate), presence that
counts a person once, a long poll refused when the counts are full, and ``/ready`` waiting on
the event loop (NEW-124). The same rules on real services: ``tests/rooms/``.
"""

import asyncio
import inspect

import pytest
from fastapi.testclient import TestClient

from agents_debate.errors import ApiError
from agents_debate.faces.http import create_app
from agents_debate.identity import Platform
from agents_debate.service import live
from agents_debate.service.live import PER_DEBATE, PER_USER, RATES, Full, Hub, Limiter
from tests.test_error_envelope import UUID0, closed_port, envelope


def test_a_credential_gets_its_rate_and_then_429_with_a_retry_time():
    now = [100.0]
    limits = Limiter(clock=lambda: now[0])
    for _ in range(RATES["turns.submit"]):
        limits.check("turns.submit", "sk_am_a")
    with pytest.raises(ApiError) as refused:
        limits.check("turns.submit", "sk_am_a")
    assert refused.value.code == "RATE_LIMITED" and refused.value.details == {"retry_after": 60}
    limits.check("turns.submit", "sk_am_b")  # another credential has its own count
    limits.check("turns.next", "sk_am_a")  # and another route
    for _ in range(1000):
        limits.check("debates.get", "sk_am_a")  # a route with no rate
    now[0] += 45
    with pytest.raises(ApiError) as later:
        limits.check("turns.submit", "sk_am_a")
    assert later.value.details == {"retry_after": 15}
    now[0] += 15
    limits.check("turns.submit", "sk_am_a")  # a new minute


def test_the_rates_are_the_design_table():
    assert RATES == {
        "events.list": 60, "turns.next": 30, "turns.submit": 20, "turns.decline": 20,
        "interventions.post": 10,
    }  # fmt: skip


def test_five_readers_per_user_and_fifty_per_debate(monkeypatch):
    monkeypatch.delenv("AD_DSN", raising=False)  # no listener: the counts need none
    hub = Hub()
    mine = [hub.join(f"d{i}", "u1") for i in range(PER_USER)]
    with pytest.raises(Full):
        hub.join("d9", "u1")
    hub.leave(mine[0])
    hub.join("d9", "u1")
    crowd = [hub.join("busy", f"user{i}") for i in range(PER_DEBATE)]
    with pytest.raises(Full):
        hub.join("busy", "one-more")
    with pytest.raises(ApiError) as refused, hub.watching("busy", "one-more"):
        pass
    assert refused.value.code == "RATE_LIMITED" and refused.value.details == {"retry_after": 30}
    for waiter in crowd:
        hub.leave(waiter)
    with hub.watching("busy", "one-more") as woken:
        hub.wake("busy")
        assert woken.is_set()


def test_presence_counts_a_person_once_and_a_change_wakes_the_room(monkeypatch):
    monkeypatch.delenv("AD_DSN", raising=False)
    hub = Hub()
    ana = {"user_id": "u1", "display_name": "ana@example.test", "role": "host"}
    first = hub.join("d", "u1", ana)
    poll = hub.join("d", "u2")  # a long poll is a reader, not a person in the room
    hub.join("d", "u1", ana)  # a second tab
    assert hub.presence("d") == [ana]
    ben = {"user_id": "u0", "display_name": "ben@example.test", "role": "participant"}
    hub.join("d", "u0", ben)
    assert first.event.is_set() and poll.event.is_set()
    assert hub.presence("d") == [ben, ana]


def test_an_async_reader_is_woken_from_another_thread(monkeypatch):
    monkeypatch.delenv("AD_DSN", raising=False)
    hub = Hub()

    async def main() -> bool:
        waiter = hub.join("d", "u1", None, asyncio.get_running_loop())
        await asyncio.to_thread(hub.wake, "d")
        await asyncio.wait_for(waiter.event.wait(), 2)
        return True

    assert asyncio.run(main())


def test_ready_waits_on_the_event_loop_not_in_a_worker_thread():
    """NEW-124: a flood of /ready held one worker thread per waiting request."""
    app = create_app(Platform(f"http://127.0.0.1:{closed_port()}"))
    ready = next(r for r in app.routes if getattr(r, "path", "") == "/ready")
    assert inspect.iscoroutinefunction(ready.endpoint)


def test_a_bad_last_event_id_is_a_validation_error():
    with TestClient(create_app(Platform(f"http://127.0.0.1:{closed_port()}"))) as client:
        path = f"/ad/v1/w/me/debates/{UUID0}/events/stream"
        bad = client.get(path, headers={"Last-Event-ID": "x", "Authorization": "Bearer sk_am_x"})
        error = envelope(bad, "VALIDATION_ERROR", 400)
        assert error["details"]["fields"] == [{"field": "Last-Event-ID", "reason": "invalid"}]
        envelope(client.get(path), "UNAUTHORIZED", 401)


def test_the_module_shares_one_hub_and_one_limiter():
    assert isinstance(live.HUB, Hub) and isinstance(live.LIMITS, Limiter)
