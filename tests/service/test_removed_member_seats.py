"""A member removed from the workspace loses the human seats they hold (R3 lenses:ADSEC-7, ADENG-5).

``members.remove`` was a pure pass-through: the seat row kept its ``user_id``, and the runner,
which fails a human turn at once only when nobody holds the seat, waited the turn out for a
holder who could never answer. No Postgres or agents_memory here: the store's transaction and
the platform are fakes, and the tests read what each was asked, in order. The wait rule this
feeds is read against real rows in tests/integration/test_run_and_waits.py (gate tier 2).
A leave the platform refuses, or that fails on its way, gives the freed seats back (ADFIX-3-2),
and a member the platform no longer knows has their seats freed all the same (ADFIX-3-1).
"""

from __future__ import annotations

from contextlib import contextmanager
from types import SimpleNamespace
from uuid import uuid4

import pytest

from agents_debate import db
from agents_debate.errors import AmError, ApiError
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


LAST_OWNER = AmError(409, {"error": {"code": "LAST_OWNER", "message": "the last owner stays"}})


class Store:
    """The tenant transaction: who opened it and when, every statement with its parameters.
    ``still_free`` is what a seat looked at for the give-back holds; ``gate`` is what the gate
    of every transaction after the first raises."""

    def __init__(self, trace: list, seats: list[tuple], still_free: bool = True, gate=None) -> None:
        self.trace, self.seats, self.asked = trace, seats, []
        self.still_free, self.gate, self.opens = still_free, gate, 0

    @contextmanager
    def tenant(self, workspace, user_id):
        self.opens += 1
        self.trace.append(("store", workspace, user_id))
        if self.opens > 1 and self.gate is not None:
            raise self.gate
        yield self, "owner"

    def execute(self, sql, params=()):
        flat = " ".join(sql.split())
        self.asked.append((flat, params))
        if flat.startswith("SELECT s.id, s.debate_id, s.position"):
            return SimpleNamespace(fetchone=lambda: None, fetchall=lambda: self.seats)
        if flat.startswith("SELECT user_id IS NULL FROM agents_debate.seats"):
            return SimpleNamespace(fetchone=lambda: (self.still_free,), fetchall=lambda: [])
        row = (7,) if "SET next_seq = next_seq + 1" in flat else None
        return SimpleNamespace(fetchone=lambda: row, fetchall=lambda: [], rowcount=1)

    def with_prefix(self, start: str) -> list[tuple]:
        return [params for sql, params in self.asked if sql.startswith(start)]


def ask(monkeypatch, caller: str, seats=(), **how):
    """The platform and the store behind one ``members.remove`` of ``caller``."""
    trace: list = []
    store = Store(trace, list(seats), **{k: v for k, v in how.items() if k != "refusal"})
    monkeypatch.setattr(db, "tenant", store.tenant)
    am = Am(caller, trace)
    am.refusal = how.get("refusal")
    return am, store


def run(am: Am, user_id: str) -> None:
    context.run(
        BY_ID["members.remove"],
        idn.UserRef(user_id=user_id),
        platform=am,
        bearer="ams_x",
        workspace=TEAM,
        lang="en",
        request_id="req_1",
    )


def remove(monkeypatch, caller: str, user_id: str, seats=(), **how):
    am, store = ask(monkeypatch, caller, seats, **how)
    run(am, user_id)
    return am.trace, store


FREED = "UPDATE agents_debate.seats SET user_id = %s WHERE id = %s"
REOFFERED = "UPDATE agents_debate.turns SET status = 'offered'"
STILL_FREE = "SELECT user_id IS NULL FROM agents_debate.seats WHERE id = %s FOR UPDATE"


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


def test_a_leave_the_platform_refuses_gives_the_seats_back(monkeypatch):
    """R3 fixes:ADFIX-3-2: the leaver's seats were freed before the platform was asked, and
    nothing gave them back when it refused (the last owner cannot leave): the owner was told to
    stay and had lost every seat and the turn in progress. A refused leave now changes nothing."""
    seat = (uuid4(), uuid4(), 1)
    am, store = ask(monkeypatch, GONE, [seat], refusal=LAST_OWNER)

    with pytest.raises(AmError, match="LAST_OWNER"):
        run(am, "me")

    assert am.trace == [
        ("store", TEAM, GONE),
        ("am", "DELETE", f"/teams/{TEAM}/members/me"),
        ("store", TEAM, GONE),
    ]
    assert store.with_prefix(STILL_FREE) == [(seat[0],)]  # looked at under the gate, locked
    assert store.with_prefix(FREED) == [(None, seat[0]), (GONE, seat[0])]
    # The turn stays on offer for its holder: what the give-back asks again matches no turn
    # that is claimed, the release having put it back on offer.
    assert store.with_prefix(REOFFERED) == [(seat[0],), (seat[0],)]
    assert all(
        "AND status = 'claimed'" in sql for sql, _params in store.asked if sql.startswith(REOFFERED)
    )
    events = [params for sql, params in store.asked if "INTO agents_debate.events" in sql]
    assert [(p[3], p[5], p[8]) for p in events] == [
        ("seat.assigned", GONE, f'{{"seat_id": "{seat[0]}", "position": 1, "user_id": null}}'),
        ("seat.assigned", GONE, f'{{"seat_id": "{seat[0]}", "position": 1, "user_id": "{GONE}"}}'),
    ]


def test_a_leave_that_fails_on_its_way_to_the_platform_gives_the_seats_back(monkeypatch):
    seat = (uuid4(), uuid4(), 0)
    am, store = ask(monkeypatch, GONE, [seat], refusal=ApiError("IDENTITY_UNAVAILABLE"))

    with pytest.raises(ApiError, match="IDENTITY_UNAVAILABLE"):
        run(am, GONE)

    assert store.with_prefix(FREED) == [(None, seat[0]), (GONE, seat[0])]


def test_a_freed_seat_that_someone_took_meantime_stays_with_them(monkeypatch):
    seat = (uuid4(), uuid4(), 2)
    am, store = ask(monkeypatch, GONE, [seat], refusal=LAST_OWNER, still_free=False)

    with pytest.raises(AmError, match="LAST_OWNER"):
        run(am, "me")

    assert store.with_prefix(STILL_FREE) == [(seat[0],)]
    assert store.with_prefix(FREED) == [(None, seat[0])]


def test_the_seats_stay_free_when_the_platform_let_the_leaver_go_and_lost_the_answer(monkeypatch):
    """The platform's answer never came; it may have ended the membership all the same. The
    store's gate then refuses the leaver, as it refuses any former member."""
    seat = (uuid4(), uuid4(), 0)
    am, store = ask(
        monkeypatch,
        GONE,
        [seat],
        refusal=ApiError("IDENTITY_UNAVAILABLE"),
        gate=ApiError("WORKSPACE_NOT_AVAILABLE"),
    )

    with pytest.raises(ApiError, match="IDENTITY_UNAVAILABLE"):
        run(am, "me")

    assert store.with_prefix(FREED) == [(None, seat[0])]


def test_a_store_that_cannot_take_the_seats_back_still_tells_why_the_leave_failed(
    monkeypatch, caplog
):
    seat = (uuid4(), uuid4(), 0)
    am, store = ask(
        monkeypatch, GONE, [seat], refusal=LAST_OWNER, gate=ApiError("STORE_UNAVAILABLE")
    )

    with pytest.raises(AmError, match="LAST_OWNER"):  # the platform's refusal, not the store's
        run(am, "me")

    assert "were not given back: STORE_UNAVAILABLE" in caplog.text
    assert store.with_prefix(FREED) == [(None, seat[0])]


def test_a_refused_leave_of_a_leaver_who_holds_no_seat_opens_no_second_transaction(monkeypatch):
    am, store = ask(monkeypatch, GONE, refusal=LAST_OWNER)

    with pytest.raises(AmError, match="LAST_OWNER"):
        run(am, "me")

    assert am.trace == [("store", TEAM, GONE), ("am", "DELETE", f"/teams/{TEAM}/members/me")]


def test_a_member_the_platform_no_longer_knows_has_their_seats_freed_all_the_same(monkeypatch):
    """R3 fixes:ADFIX-3-1: the platform answers "no such member" when the membership ended
    elsewhere (its own team screen and commands), or when an owner retries a removal whose
    store transaction failed after the platform's 204. The seats stayed held, and the retry was
    refused: the runner then waited each of their turns out to its deadline."""
    seat = (uuid4(), uuid4(), 0)
    no_member = AmError(
        404,
        {
            "error": {
                "code": "NOT_FOUND",
                "message": "no such member",
                "details": {"object": "member"},
            }
        },
    )
    trace, store = remove(monkeypatch, OWNER, GONE, [seat], refusal=no_member)

    assert trace == [("am", "DELETE", f"/teams/{TEAM}/members/{GONE}"), ("store", TEAM, OWNER)]
    assert store.with_prefix(FREED) == [(None, seat[0])]
    assert store.with_prefix(REOFFERED) == [(seat[0],)]


def test_another_not_found_is_passed_on_and_frees_nothing(monkeypatch):
    no_team = AmError(
        404,
        {"error": {"code": "NOT_FOUND", "message": "no such team", "details": {"object": "team"}}},
    )
    am, store = ask(monkeypatch, OWNER, [(uuid4(), uuid4(), 0)], refusal=no_team)

    with pytest.raises(AmError, match="NOT_FOUND"):
        run(am, GONE)

    assert am.trace == [("am", "DELETE", f"/teams/{TEAM}/members/{GONE}")] and store.asked == []
