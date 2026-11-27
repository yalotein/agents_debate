"""A member removed from the workspace loses the human seats they hold (R3 lenses:ADSEC-7, ADENG-5).

``members.remove`` was a pure pass-through: the seat row kept its ``user_id``, and the runner,
which fails a human turn at once only when nobody holds the seat, waited the turn out for a
holder who could never answer. No Postgres or agents_memory here: the store's transaction and
the platform are fakes, and the tests read what each was asked, in order. The wait rule this
feeds is read against real rows in tests/integration/test_run_and_waits.py (gate tier 2).
"""

from __future__ import annotations

from contextlib import contextmanager
from types import SimpleNamespace
from uuid import uuid4

import pytest

from agents_debate import db
from agents_debate.errors import AmError
from agents_debate.identity import Platform, Principal
from agents_debate.service import context
from agents_debate.service import identity as idn
from agents_debate.service.registry import BY_ID

TEAM = "team_" + "b" * 32
OWNER, GONE = "usr_owner", "usr_gone"


class Am(Platform):
    """The platform: who the caller is, what it was asked and when, and when it refuses."""

    def __init__(self, caller: str, trace: list) -> None:
        super().__init__("http://am.invalid")
        self.caller, self.trace, self.refusal = caller, trace, None

    def principal(self, bearer, **_):
        return Principal(self.caller, "x@example.test", "session", None, None, "en")

    def call(self, method, path, **_):
        self.trace.append(("am", method, path))
        if self.refusal is not None:
            raise self.refusal
        return 204, None


class Store:
    """The tenant transaction: who opened it and when, every statement with its parameters."""

    def __init__(self, trace: list, seats: list[tuple]) -> None:
        self.trace, self.seats, self.asked = trace, seats, []

    @contextmanager
    def tenant(self, workspace, user_id):
        self.trace.append(("store", workspace, user_id))
        yield self, "owner"

    def execute(self, sql, params=()):
        flat = " ".join(sql.split())
        self.asked.append((flat, params))
        if flat.startswith("SELECT s.id, s.debate_id, s.position"):
            return SimpleNamespace(fetchone=lambda: None, fetchall=lambda: self.seats)
        row = (7,) if "SET next_seq = next_seq + 1" in flat else None
        return SimpleNamespace(fetchone=lambda: row, fetchall=lambda: [], rowcount=1)

    def with_prefix(self, start: str) -> list[tuple]:
        return [params for sql, params in self.asked if sql.startswith(start)]


def remove(monkeypatch, caller: str, user_id: str, seats=()):
    trace: list = []
    store = Store(trace, list(seats))
    monkeypatch.setattr(db, "tenant", store.tenant)
    am = Am(caller, trace)
    context.run(
        BY_ID["members.remove"],
        idn.UserRef(user_id=user_id),
        platform=am,
        bearer="ams_x",
        workspace=TEAM,
        lang="en",
        request_id="req_1",
    )
    return trace, store


FREED = "UPDATE agents_debate.seats SET user_id = %s WHERE id = %s"
REOFFERED = "UPDATE agents_debate.turns SET status = 'offered'"


def test_an_owner_s_removal_frees_the_member_s_human_seats_once_the_platform_agreed(monkeypatch):
    seats = [(uuid4(), uuid4(), 0), (uuid4(), uuid4(), 2)]
    trace, store = remove(monkeypatch, OWNER, GONE, seats)

    assert trace == [("am", "DELETE", f"/teams/{TEAM}/members/{GONE}"), ("store", TEAM, OWNER)]
    look, looked_for = store.asked[0]
    assert looked_for == (GONE,)  # the one removed, looked for in the caller's transaction
    assert "s.kind = 'human'" in look and "NOT IN ('completed', 'stopped', 'failed')" in look
    assert store.with_prefix(FREED) == [(None, seat) for seat, _debate, _position in seats]
    # A turn the holder claimed goes back on offer, as seats.assign with release puts it
    assert store.with_prefix(REOFFERED) == [(seat,) for seat, _debate, _position in seats]
    events = [params for sql, params in store.asked if "INTO agents_debate.events" in sql]
    assert [(p[3], p[5], p[8]) for p in events] == [
        (
            "seat.assigned",
            OWNER,
            f'{{"seat_id": "{seat}", "position": {position}, "user_id": null}}',
        )
        for seat, _debate, position in seats
    ]
    audit = [params for sql, params in store.asked if "INTO agents_debate.audit_log" in sql]
    assert audit == [
        (TEAM, OWNER, str(seat), '{"actor_kind": "user", "user_id": null}', "req_1")
        for seat, _debate, _position in seats
    ]


def test_the_platform_s_refusal_frees_nothing(monkeypatch):
    trace: list = []
    store = Store(trace, [(uuid4(), uuid4(), 0)])
    monkeypatch.setattr(db, "tenant", store.tenant)
    am = Am(OWNER, trace)
    am.refusal = AmError(403, {"error": {"code": "OWNER_REQUIRED", "message": "not yours"}})

    with pytest.raises(AmError, match="OWNER_REQUIRED"):
        context.run(
            BY_ID["members.remove"],
            idn.UserRef(user_id=GONE),
            platform=am,
            bearer="ams_x",
            workspace=TEAM,
            lang="en",
            request_id="req_1",
        )

    assert trace == [("am", "DELETE", f"/teams/{TEAM}/members/{GONE}")] and store.asked == []


@pytest.mark.parametrize("own_id", [GONE, "me"])
def test_a_leaver_s_seats_go_free_before_the_platform_lets_them_go(monkeypatch, own_id):
    """The store's gate refuses a former member: a leaver's seats are freed while they can still
    open the transaction, by AM's ``members/me`` route's order."""
    seat = (uuid4(), uuid4(), 1)
    trace, store = remove(monkeypatch, GONE, own_id, [seat])

    assert trace == [("store", TEAM, GONE), ("am", "DELETE", f"/teams/{TEAM}/members/me")]
    assert store.with_prefix(FREED) == [(None, seat[0])]
    assert store.with_prefix(REOFFERED) == [(seat[0],)]
    audit = [params for sql, params in store.asked if "INTO agents_debate.audit_log" in sql]
    assert audit == [(TEAM, GONE, str(seat[0]), '{"actor_kind": "user", "user_id": null}', "req_1")]


def test_a_member_who_holds_no_seat_is_removed_after_one_look(monkeypatch):
    _trace, store = remove(monkeypatch, OWNER, GONE)

    assert [params for _sql, params in store.asked] == [(GONE,)]


def test_the_removal_declares_the_events_it_writes(monkeypatch):
    """R3 fixes:ADFIX-3-3: ``members.remove`` writes a ``seat.assigned`` event into every live
    debate where the one removed held a human seat, while its registry row, the source of the
    parity golden, declared that it emits nothing."""
    from agents_debate.service.registry import BY_ID

    _trace, store = remove(monkeypatch, OWNER, GONE, [(uuid4(), uuid4(), 0), (uuid4(), uuid4(), 1)])

    written = {params[3] for sql, params in store.asked if "INTO agents_debate.events" in sql}
    assert written == set(BY_ID["members.remove"].emits) == {"seat.assigned"}
