"""Unit tests for the fixes of the join-lane review (no Postgres or agents_memory required).

- BACKEND-1: ``members.list`` passes the store gate before its cached roster can answer, in a
  transaction that is closed before agents_memory is asked.
- BACKEND-2: ``agents.remove`` and the writer of a seat hold the agent's row against each other.
- SECURITY-1: ``AD_MEMORY_PUBLIC_URL`` with user information is never published.
"""

from __future__ import annotations

from contextlib import contextmanager
from types import SimpleNamespace
from uuid import uuid4

import pytest

from agents_debate import db
from agents_debate.errors import ApiError
from agents_debate.identity import LOOKUP_TTL, Platform, Principal
from agents_debate.service import agents, context, debates, doctor
from agents_debate.service import identity as idn
from agents_debate.service.registry import BY_ID
from agents_debate.web_session import forward

TEAM = "team_" + "a" * 32
B = "ams_b"
ROSTER = {"members": [{"user_id": "u-a"}, {"user_id": "u-b"}], "next_cursor": None}


class Am(Platform):
    """agents_memory as one API process sees it: the same roster every time, counted, and a
    workspace list the test can change behind the process's back."""

    def __init__(self) -> None:
        self.now = 1000.0
        super().__init__("http://am.invalid", clock=lambda: self.now)
        self.rosters = 0
        self.teams = [TEAM]

    def principal(self, bearer, **_):
        return Principal("u-b", "b@example.test", "session", None, None, "en")

    def call(self, method, path, **_):
        if path == "/tools/list_workspaces":
            return 200, {"workspaces": [{"workspace_id": t, "kind": "team"} for t in self.teams]}
        self.rosters += 1
        return 200, dict(ROSTER)


class Recorder:
    """A connection that writes down every statement; statement ``at`` answers ``row``, the rest
    none."""

    def __init__(self, at: int, row: tuple) -> None:
        self.sql: list[str] = []
        self.at, self.row = at, row
        self.inserted: list = []

    def execute(self, sql: str, params: tuple = ()):
        row = self.row if len(self.sql) == self.at else None
        self.sql.append(sql)
        return SimpleNamespace(fetchone=lambda: row, fetchall=lambda: [], rowcount=0)

    def cursor(self):
        return Cursor(self)


class Cursor:
    def __init__(self, conn: Recorder) -> None:
        self.conn = conn

    def __enter__(self) -> Cursor:
        return self

    def __exit__(self, *_exc: object) -> None:
        pass

    def executemany(self, sql: str, rows: list[tuple]) -> None:
        self.conn.inserted.append((sql, list(rows)))


def test_members_list_passes_the_store_gate_before_its_cached_answer(monkeypatch):
    am = Am()
    gate: dict[str, object] = {}

    @contextmanager
    def tenant(workspace, user_id):
        gate["asked"] = (workspace, user_id)
        if gate.get("refuse"):
            raise ApiError("WORKSPACE_NOT_AVAILABLE")
        yield object(), "member"

    monkeypatch.setattr(db, "tenant", tenant)

    def roster():
        return context.run(
            BY_ID["members.list"], idn.Page(), platform=am, bearer=B, workspace=TEAM,
            lang="en", request_id="req_1",
        )  # fmt: skip

    # Two roster reads: the gate each time, agents_memory once (the second is the cached answer).
    assert [m["user_id"] for m in roster().members] == ["u-a", "u-b"]
    assert [m["user_id"] for m in roster().members] == ["u-a", "u-b"]
    assert gate["asked"] == (TEAM, "u-b") and am.rosters == 1

    # B is removed in agents_memory itself: nothing in this process dropped the cache, but the
    # gate refuses, so the roster that is still cached is not answered.
    gate["refuse"] = True
    with pytest.raises(ApiError) as caught:
        roster()
    assert caught.value.code == "WORKSPACE_NOT_AVAILABLE"
    assert am.rosters == 1


def test_members_list_holds_no_transaction_while_it_waits_on_agents_memory(monkeypatch):
    """The gate is a transaction of its own: closed before the roster is asked for, so a slow
    agents_memory holds no ``ad_app`` transaction open (the rule at the top of ``context.py``)."""
    held: list[str] = []

    @contextmanager
    def tenant(workspace, user_id):
        held.append(workspace)
        try:
            yield object(), "member"
        finally:
            held.pop()

    monkeypatch.setattr(db, "tenant", tenant)
    am = Am()
    answer = am.call

    def call(method, path, **kwargs):
        assert held == [], "the store gate's transaction is open while agents_memory is asked"
        return answer(method, path, **kwargs)

    am.call = call  # type: ignore[method-assign]
    context.run(
        BY_ID["members.list"], idn.Page(), platform=am, bearer=B, workspace=TEAM,
        lang="en", request_id="req_6",
    )  # fmt: skip
    assert held == [] and am.rosters == 1


def test_other_pass_throughs_still_never_open_the_store(monkeypatch):
    """Only the cached roster read is gated: a plain pass-through still needs no store."""

    @contextmanager
    def tenant(workspace, user_id):
        raise AssertionError("a pass-through opened the store")
        yield  # pragma: no cover

    monkeypatch.setattr(db, "tenant", tenant)
    am = Am()
    am.call = lambda method, path, **_: (200, {"workspaces": []})  # type: ignore[method-assign]
    answer = context.run(
        BY_ID["workspaces.list"], idn.NoFields(), platform=am, bearer=B, workspace=None,
        lang="en", request_id="req_2",
    )  # fmt: skip
    assert answer.model_dump() == {"workspaces": []}


def test_workspaces_list_states_its_bound_one_cache_life_behind_a_change_made_elsewhere():
    """The bound ``identity`` states: a team the caller lost anywhere but through this process
    stays in their own list until the lookup cache expires, and no longer."""
    am = Am()
    _, before = forward(am, "workspaces.list", bearer=B)
    am.teams.clear()  # B lost the team in agents_memory itself: nothing ran in this process
    _, still = forward(am, "workspaces.list", bearer=B)
    assert (
        [w["workspace_id"] for w in still["workspaces"]]
        == [TEAM]
        == [w["workspace_id"] for w in before["workspaces"]]
    )
    am.now += LOOKUP_TTL + 1
    _, after = forward(am, "workspaces.list", bearer=B)
    assert after["workspaces"] == []


def test_agents_remove_holds_the_agent_row_from_its_lookup_to_its_delete():
    conn = Recorder(0, (uuid4(), "u-host", "my-box", "connected"))
    ctx = context.Ctx(
        Principal("u-host", "h@example.test", "session", None, None, "en"),
        "en",
        "req_3",
        Am(),
        workspace=TEAM,
        role="member",
        conn=conn,
    )
    agents.remove(ctx, agents.AgentRef(agent_id="my-box"))
    lookup, seats, delete = conn.sql[0], conn.sql[1], conn.sql[2]
    assert "FROM agents_debate.agents" in lookup and lookup.endswith(" FOR UPDATE")
    assert "FROM agents_debate.seats" in seats  # read while the row is held
    assert delete.startswith("DELETE FROM agents_debate.agents")


def test_a_seat_that_names_an_agent_shares_the_agents_row_until_the_transaction_ends():
    conn = Recorder(1, (uuid4(), "u-host", "my-box", "connected"))
    ctx = context.Ctx(
        Principal("u-host", "h@example.test", "session", None, None, "en"),
        "en",
        "req_4",
        Am(),
        workspace=TEAM,
        role="member",
        conn=conn,
    )
    seat = debates.Seat(name="Ada", stance="support", kind="connected", agent="my-box")
    debates._put_seats(ctx, uuid4(), [seat])
    lookup, delete = conn.sql[1], conn.sql[2]
    assert "FROM agents_debate.agents" in lookup and lookup.endswith(" FOR KEY SHARE")
    assert delete.startswith("DELETE FROM agents_debate.seats")


def test_every_other_lookup_of_an_agent_takes_no_lock():
    conn = Recorder(0, (uuid4(), "u-host", "my-box", "connected"))
    ctx = context.Ctx(
        Principal("u-host", "h@example.test", "session", None, None, "en"),
        "en",
        "req_5",
        Am(),
        workspace=TEAM,
        role="member",
        conn=conn,
    )
    agents.find(ctx, "my-box")
    assert conn.sql == [
        "SELECT id, owner_user_id, name, kind FROM agents_debate.agents"
        " WHERE name = %s OR id::text = %s"
    ]


@pytest.mark.parametrize(
    "raw",
    [
        "https://viewer:throwaway@memory.example.test/",
        "https://viewer@memory.example.test/",
        "https://:throwaway@memory.example.test/",
        "https://memory.example.test:not-a-port",
    ],
)
def test_memory_public_url_holding_user_information_is_never_published(monkeypatch, raw):
    monkeypatch.setenv("AD_MEMORY_PUBLIC_URL", raw)
    assert doctor.public_memory_url() is None
    assert doctor.memory_status(doctor.Check(name="memory", ok=True)).public_url is None
    monkeypatch.setenv("AD_MEMORY_PUBLIC_URL", "https://memory.example.test/workbench/")
    assert doctor.public_memory_url() == "https://memory.example.test/workbench"
