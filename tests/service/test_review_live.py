"""Tier-2 live tests for the fixes of the join-lane review (real Postgres, real agents_memory).

BACKEND-2: ``agents.remove`` and the writer of a seat hold the agent's row against each other,
so a debate created or edited in the same instant as a removal never keeps a seat that names a
deleted agent (NEW-259). ``seats.agent_id`` has no foreign key, so code is what refuses it: two
transactions are interleaved on purpose, each paused where the race would be, and each is made to
wait on the other's row lock before it goes on.
"""

from __future__ import annotations

import threading
import time
import uuid
from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient

from agents_debate import db
from agents_debate.errors import ApiError
from agents_debate.faces.http import create_app
from agents_debate.identity import Platform, Principal
from agents_debate.service import agents, debates
from agents_debate.service.context import Ctx
from tests.service.support import new_team, person
from tests.store.support import connect
from tests.tier2 import requires_tier2

pytestmark = requires_tier2

WAIT_S = 30


@pytest.fixture(scope="module")
def room():
    a = person()
    team = new_team(a)
    with TestClient(create_app()) as api:
        yield api, a, team


def register(api, a, team) -> str:
    name = f"locked-{uuid.uuid4().hex[:6]}"
    made = api.post(f"/ad/v1/w/{team}/agents", json={"name": name}, headers=_auth(a))
    assert made.status_code == 201, made.text
    return name


def _auth(who) -> dict[str, str]:
    return {"Authorization": f"Bearer {who.token}"}


class Pausing:
    """A connection whose thread stops right after one statement ran, until ``go`` is set."""

    def __init__(self, conn, marker: str, paused: threading.Event, go: threading.Event) -> None:
        self.conn, self.marker, self.paused, self.go = conn, marker, paused, go

    def execute(self, sql, params=()):
        cur = self.conn.execute(sql, params)
        if self.marker in sql:
            self.paused.set()
            assert self.go.wait(WAIT_S), "the other transaction never reached the lock"
        return cur

    def cursor(self):
        return self.conn.cursor()


def ctx_of(a, team, conn, role) -> Ctx:
    return Ctx(
        Principal(a.user_id, a.email, "session", None, None, "en"), "en", "req-lock", Platform(),
        workspace=team, role=role, conn=conn,
    )  # fmt: skip


@contextmanager
def transaction(a, team, marker: str | None, paused=None, go=None):
    with db.tenant(team, a.user_id) as (conn, role):
        if marker is not None:
            assert isinstance(paused, threading.Event) and isinstance(go, threading.Event)
            conn = Pausing(conn, marker, paused, go)
        yield ctx_of(a, team, conn, role)


def someone_waits_on_a_lock() -> bool:
    deadline = time.monotonic() + WAIT_S
    while time.monotonic() < deadline:
        with connect("owner") as conn:
            waiting = conn.execute(
                "SELECT count(*) FROM pg_stat_activity"
                " WHERE wait_event_type = 'Lock' AND datname = current_database()"
            ).fetchone()[0]
        if waiting:
            return True
        time.sleep(0.05)
    return False


def run(results: dict[str, str], who: str, work) -> threading.Thread:
    def go():
        try:
            work()
            results[who] = "ok"
        except ApiError as exc:
            results[who] = exc.code

    thread = threading.Thread(target=go)
    thread.start()
    return thread


def seat_request(name: str, topic: str) -> debates.CreateRequest:
    return debates.CreateRequest(
        topic=topic,
        seats=[
            debates.Seat(name="Ada", stance="support", kind="connected", agent=name),
            debates.Seat(name="Ben", stance="oppose", kind="claude_code"),
        ],
    )  # fmt: skip


def test_a_seat_written_while_its_agent_is_removed_waits_and_finds_no_agent(room):
    api, a, team = room
    name = register(api, a, team)
    topic = f"Should a seat outlive its agent? {uuid.uuid4().hex[:6]}"
    paused, go = threading.Event(), threading.Event()
    results: dict[str, str] = {}

    def remove():
        with transaction(a, team, " FOR UPDATE", paused, go) as ctx:
            agents.remove(ctx, agents.AgentRef(agent_id=name))

    def create():
        with transaction(a, team, None) as ctx:
            debates.create(ctx, seat_request(name, topic))

    remover = run(results, "remover", remove)
    assert paused.wait(WAIT_S)  # the removal holds the agent's row and has not looked at seats yet
    writer = run(results, "writer", create)
    assert someone_waits_on_a_lock()  # the seat's lookup of its agent waits on that row
    go.set()
    remover.join(WAIT_S)
    writer.join(WAIT_S)
    assert results == {"remover": "ok", "writer": "NOT_FOUND"}
    listed = api.get(f"/ad/v1/w/{team}/debates", headers=_auth(a)).json()["items"]
    assert not [d for d in listed if d["topic"] == topic]  # nothing of that debate was kept


def test_an_agent_is_not_removed_while_a_seat_that_names_it_is_being_written(room):
    api, a, team = room
    name = register(api, a, team)
    topic = f"Should a removal wait for a seat? {uuid.uuid4().hex[:6]}"
    paused, go = threading.Event(), threading.Event()
    results: dict[str, str] = {}

    def create():
        with transaction(a, team, " FOR KEY SHARE", paused, go) as ctx:
            debates.create(ctx, seat_request(name, topic))

    def remove():
        with transaction(a, team, None) as ctx:
            agents.remove(ctx, agents.AgentRef(agent_id=name))

    writer = run(results, "writer", create)
    assert paused.wait(WAIT_S)  # the seat's lookup holds a shared lock; the seat is not written yet
    remover = run(results, "remover", remove)
    assert someone_waits_on_a_lock()  # the removal waits for the seat to be written
    go.set()
    writer.join(WAIT_S)
    remover.join(WAIT_S)
    assert results == {"writer": "ok", "remover": "AGENT_IN_USE"}
    found = api.get(f"/ad/v1/w/{team}/agents", headers=_auth(a)).json()["items"]
    assert name in [agent["name"] for agent in found]  # refused, so the agent is still there
