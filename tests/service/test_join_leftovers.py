"""Unit tests for Join row J.1 leftovers (no Postgres or agents_memory required).

Covers NEW-252 (debates.update keeps human seat holders), NEW-253 (debates.list returns round,
rounds and seats_by_kind), NEW-254 (30 s identity & workspace/member lookup cache with
invalidation), NEW-256 (turn.progress phase offered vs writing), NEW-259 (agents.remove refused
with AGENT_IN_USE), and NEW-260 (system.doctor runners, memory, remote_protocol and bridges).
"""

from __future__ import annotations

import threading
import time
from contextlib import contextmanager
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from starlette.responses import Response

from agents_debate.errors import CODES, AmError, ApiError
from agents_debate.i18n import catalogue
from agents_debate.identity import Platform, Principal
from agents_debate.service import agents, debates, doctor, events, identity, turns
from agents_debate.service.context import Ctx
from agents_debate.web_session import forward, sign_out

TEAM_A = "team_" + "a" * 32
TEAM_B = "team_" + "b" * 32


class Clock:
    def __init__(self, start: float = 1000.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now


class FakeCursor:
    def __init__(self, conn: FakeConn) -> None:
        self.conn = conn

    def __enter__(self) -> FakeCursor:
        return self

    def __exit__(self, *_exc: object) -> None:
        pass

    def executemany(self, sql: str, rows: list[tuple]) -> None:
        self.conn.many.append((sql, list(rows)))


class FakeConn:
    """Minimal psycopg-like connection recording queries and returning scripted results."""

    def __init__(self, answers: list[list[tuple]] | None = None) -> None:
        self.answers = list(answers or [])
        self.queries: list[tuple[str, tuple]] = []
        self.many: list[tuple[str, list[tuple]]] = []

    def execute(self, sql: str, params: tuple = ()) -> SimpleNamespace:
        self.queries.append((sql, params))
        rows = self.answers.pop(0) if self.answers else []
        return SimpleNamespace(
            fetchall=lambda: rows,
            fetchone=lambda: rows[0] if rows else None,
            rowcount=len(rows),
        )

    def cursor(self) -> FakeCursor:
        return FakeCursor(self)


def make_ctx(conn: FakeConn | None = None, user: str = "u-host", role: str = "member") -> Ctx:
    return Ctx(
        principal=Principal(user, f"{user}@example.test", "session", None, None, "en"),
        lang="en",
        request_id="req_test",
        platform=Platform("http://127.0.0.1:9"),
        workspace=TEAM_A,
        role=role,
        conn=conn,
        bearer="ams_token_host",
    )


# -- NEW-259: agents.remove refused with AGENT_IN_USE ------------------------------------------


def test_agents_remove_refuses_while_seated_in_non_ended_debates():
    agent_id, d1, d2 = uuid4(), uuid4(), uuid4()
    now = datetime.now(UTC)
    conn = FakeConn(
        [
            [(agent_id, "u-host", "my-box", "connected")],  # agents.find
            [
                (d1, "Live debate", "Topic 1", "running", now),
                (d2, "", "Untitled draft topic", "draft", now),
            ],
        ]
    )
    ctx = make_ctx(conn)
    with pytest.raises(ApiError) as caught:
        agents.remove(ctx, agents.AgentRef(agent_id="my-box"))
    assert caught.value.code == "AGENT_IN_USE"
    assert caught.value.status == 409
    assert caught.value.details == {
        "debates": [
            {"id": str(d1), "title": "Live debate", "status": "running"},
            {"id": str(d2), "title": "Untitled draft topic", "status": "draft"},
        ]
    }
    assert not any("DELETE FROM agents_debate.agents" in sql for sql, _ in conn.queries)
    assert CODES["AGENT_IN_USE"] == (409, 7)
    for lang in ("en", "zh"):
        assert catalogue(lang).get("error.AGENT_IN_USE.message")
        assert catalogue(lang).get("error.AGENT_IN_USE.hint")


def test_agents_remove_deletes_when_not_seated_in_active_debates():
    """Regression guard, not a statement of row J.2: it holds at a136134 too. It is the delete path as it was; the AGENT_IN_USE refusal above it is this row's."""
    agent_id = uuid4()
    conn = FakeConn([[(agent_id, "u-host", "my-box", "connected")], [], [], []])
    agents.remove(make_ctx(conn), agents.AgentRef(agent_id="my-box"))
    assert any("DELETE FROM agents_debate.agents" in sql for sql, _ in conn.queries)
    assert any("audit_log" in sql for sql, _ in conn.queries)


# -- NEW-252: debates.update keeps human seat holders ------------------------------------------


def test_put_seats_preserves_existing_human_holders_and_released_seats():
    debate_id = uuid4()
    conn = FakeConn([[("Bo", "u-bob"), ("Free", None)]])
    seats = [
        debates.Seat(name="Ana", stance="support", kind="claude_code"),
        debates.Seat(name="Bo", stance="oppose", kind="human"),
        debates.Seat(name="Free", stance="neutral", kind="human"),
        debates.Seat(name="Cara", stance="neutral", kind="human"),
    ]
    debates._put_seats(make_ctx(conn, user="u-host"), debate_id, seats)
    assert len(conn.many) == 1
    inserted = {row[3]: row[9] for row in conn.many[0][1]}  # name -> user_id
    assert inserted == {"Ana": None, "Bo": "u-bob", "Free": None, "Cara": "u-host"}


# -- NEW-253: debates.list returns round, rounds and seats_by_kind -----------------------------


def test_list_debates_populates_round_rounds_and_seats_by_kind():
    d1, parent_id, now = uuid4(), uuid4(), datetime.now(UTC)
    row = (
        d1,
        "Adopt X",
        "Should we adopt X?",
        "en",
        "running",
        None,
        "u-host",
        now,
        None,
        2,
        False,
        5,
        {"claude_code": 2, "human": 1},
        str(parent_id),
        {
            "verdict": None,
            "claims": {"open": 3},
            "carried": ["A2"],
        },  # what its record holds (I-039)
    )
    conn = FakeConn([[row]])
    page = debates.list_debates(make_ctx(conn), debates.ListRequest())
    assert len(page.items) == 1
    item = page.items[0]
    assert item.round == 2
    assert item.rounds == 5
    assert item.seats_by_kind == {"claude_code": 2, "human": 1}
    assert (item.verdict, item.claims["open"], item.carried) == (None, 3, ["A2"])
    assert item.from_debate_id == parent_id
    assert "jsonb_object_agg" in conn.queries[0][0]


# -- NEW-254: 30 s identity & workspace/member lookup cache ------------------------------------


def _mock_platform(clock: Clock) -> tuple[Platform, list[tuple[str, str, str | None]]]:
    """A Platform whose ``call`` answers canned AM responses and logs every upstream request."""
    platform = Platform("http://127.0.0.1:9", clock=clock)
    sent: list[tuple[str, str, str | None]] = []
    state = {"version": 0, "fail_members": False}

    def fake_call(
        method: str,
        path: str,
        *,
        bearer: str | None = None,
        json: object = None,
        params: dict | None = None,
        lang: str = "en",
        client_ip: str | None = None,
    ) -> tuple[int, object]:
        sent.append((method, path, bearer))
        if path == "/me":
            time.sleep(0.02)
            uid = "u-a" if bearer == "ams_a" else "u-b"
            return 200, {
                "user_id": uid,
                "email": f"{uid}@example.test",
                "auth_method": "session",
                "key_kind": None,
                "pinned_workspace_id": None,
                "language": "en",
            }
        if path == "/tools/list_workspaces":
            return 200, {"workspaces": [{"workspace_id": TEAM_A, "v": state["version"]}]}
        if path == "/teams" and method == "POST":
            state["version"] += 1
            return 201, {"team_id": TEAM_B}
        if path.endswith("/members") and method == "GET":
            if state["fail_members"]:
                raise AmError(404, {"error": {"code": "WORKSPACE_NOT_AVAILABLE"}})
            cursor = (params or {}).get("cursor")
            return 200, {"members": [{"user_id": "u-a", "v": state["version"]}], "cursor": cursor}
        if path.endswith("/members") and method == "POST":
            state["version"] += 1
            return 201, {"invite_id": "inv_1"}
        if "/members/" in path and method == "DELETE":
            state["version"] += 1
            return 204, None
        if path.endswith("/accept") and method == "POST":
            state["version"] += 1
            return 200, {"team_id": TEAM_A}
        if path == "/auth/session" and method == "DELETE":
            return 204, None
        raise AssertionError(f"unexpected call: {method} {path}")

    platform.call = fake_call  # type: ignore[method-assign]
    platform._test_state = state  # type: ignore[attr-defined]
    return platform, sent


def test_principal_cache_coalesces_cold_burst_and_whoami_hits_zero_extra_calls():
    clock = Clock()
    platform, sent = _mock_platform(clock)
    results: list[Principal] = []
    barrier = threading.Barrier(4)

    def worker() -> None:
        barrier.wait()
        results.append(platform.principal("ams_a"))

    threads = [threading.Thread(target=worker) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(5)
    assert len(results) == 4 and len({r.user_id for r in results}) == 1
    assert sent == [("GET", "/me", "ams_a")]  # 4 concurrent requests -> 1 upstream /me
    ctx = Ctx(results[0], "en", "req_1", platform, bearer="ams_a")
    assert identity.whoami(ctx, identity.NoFields()).model_dump()["user_id"] == "u-a"
    assert len(sent) == 1


def test_lookup_cache_hits_and_invalidates_on_mutations_logout_and_expiry():
    clock = Clock()
    platform, sent = _mock_platform(clock)

    # Repeated workspaces.list and members.list hit cache per credential & pagination key.
    _, ws1 = forward(platform, "workspaces.list", bearer="ams_a", body={})
    ws1["workspaces"].append({"mutated": True})  # caller mutation must not poison cache
    _, ws2 = forward(platform, "workspaces.list", bearer="ams_a", body={})
    assert len(ws2["workspaces"]) == 1 and ws2["workspaces"][0]["v"] == 0
    assert len(sent) == 1

    _, m1 = forward(platform, "members.list", bearer="ams_a", path={"ws": TEAM_A})
    _, m2 = forward(platform, "members.list", bearer="ams_a", path={"ws": TEAM_A})
    assert m1 == m2 and len(sent) == 2
    # Different cursor or credential or workspace misses cache cleanly.
    forward(platform, "members.list", bearer="ams_a", path={"ws": TEAM_A}, query={"cursor": "c2"})
    forward(platform, "members.list", bearer="ams_a", path={"ws": TEAM_B})
    forward(platform, "members.list", bearer="ams_b", path={"ws": TEAM_A})
    assert len(sent) == 5

    # workspaces.create invalidates caller's workspaces.list only.
    forward(platform, "workspaces.create", bearer="ams_a", body={"name": "New"})
    _, ws3 = forward(platform, "workspaces.list", bearer="ams_a", body={})
    assert ws3["workspaces"][0]["v"] == 1
    before = len(sent)
    forward(platform, "members.list", bearer="ams_a", path={"ws": TEAM_B})  # still cached
    assert len(sent) == before

    # members.add / members.remove invalidate that workspace's members.list + workspaces.list
    # across ALL credentials, leaving other teams cached.
    forward(platform, "members.add", bearer="ams_a", path={"ws": TEAM_A}, body={"email": "x@y"})
    _, m_b = forward(platform, "members.list", bearer="ams_b", path={"ws": TEAM_A})
    assert m_b["members"][0]["v"] == 2  # B sees fresh roster, not stale cache
    before = len(sent)
    forward(platform, "members.list", bearer="ams_a", path={"ws": TEAM_B})  # TEAM_B untouched
    assert len(sent) == before

    forward(platform, "members.remove", bearer="ams_a", path={"ws": TEAM_A, "user_id": "u-b"})
    _, m_after = forward(platform, "members.list", bearer="ams_b", path={"ws": TEAM_A})
    assert m_after["members"][0]["v"] == 3

    # invites.accept invalidates caller's workspaces.list and the joined team's members.list.
    forward(platform, "invites.accept", bearer="ams_b", path={"invite_id": "inv_1"})
    _, m_joined = forward(platform, "members.list", bearer="ams_a", path={"ws": TEAM_A})
    assert m_joined["members"][0]["v"] == 4

    # sign_out invalidates BOTH principal and lookups for that credential, not others.
    platform.principal("ams_a")
    platform.principal("ams_b")
    forward(platform, "workspaces.list", bearer="ams_a", body={})
    forward(platform, "workspaces.list", bearer="ams_b", body={})
    sign_out(platform, "ams_a", Response())
    before = len(sent)
    forward(platform, "workspaces.list", bearer="ams_b", body={})  # B still cached
    assert len(sent) == before
    platform.principal("ams_a")
    forward(platform, "workspaces.list", bearer="ams_a", body={})  # A re-fetches both
    assert len(sent) == before + 2

    # Errors are never cached for lookups, and TTL expiry re-fetches.
    clock.now += 31.0
    platform._test_state["fail_members"] = True  # type: ignore[attr-defined]
    with pytest.raises(AmError):
        forward(platform, "members.list", bearer="ams_b", path={"ws": TEAM_A})
    platform._test_state["fail_members"] = False  # type: ignore[attr-defined]
    _, recovered = forward(platform, "members.list", bearer="ams_b", path={"ws": TEAM_A})
    assert recovered["members"][0]["v"] == 4


# -- NEW-256: turn.progress phase offered vs writing -------------------------------------------


@pytest.mark.parametrize(
    ("row", "expected"),
    [
        (
            ("u-host", "turn-1", "offered", False, 12.9),
            {"turn_id": "turn-1", "phase": "offered", "elapsed_s": 12},
        ),
        (
            ("u-host", "turn-2", "offered", True, 3.0),
            {"turn_id": "turn-2", "phase": "offered", "elapsed_s": 3},
        ),
        (
            ("u-host", "turn-3", "claimed", True, 7.4),
            {"turn_id": "turn-3", "phase": "writing", "elapsed_s": 7},
        ),
        # Regression guard, not a statement of row J.2: no turn is None at a136134 too.
        (("u-host", None, None, None, None), None),
    ],
)
def test_events_room_reports_offered_until_claimed(monkeypatch, row, expected):
    from agents_debate import db

    conn = FakeConn([[row]])

    @contextmanager
    def fake_tenant(_ws: str, _user: str):
        yield conn, "member"

    monkeypatch.setattr(db, "tenant", fake_tenant)
    role, turn = events.room(make_ctx(), uuid4())
    assert role == "host" and turn == expected


def test_seats_assign_clears_claimed_at_when_reoffering_turn():
    debate_id, seat_id = uuid4(), uuid4()
    conn = FakeConn([[("u-host", "running", "human", "u-old", 1)]])
    monkeypatch_read = MagicMock(return_value="ok")
    orig_read, orig_event = turns.read, turns._append_event
    turns.read = monkeypatch_read  # type: ignore[assignment]
    turns._append_event = lambda *_a, **_k: 1  # type: ignore[assignment]
    try:
        turns.assign(
            make_ctx(conn, user="u-host"),
            turns.AssignRequest(debate_id=debate_id, seat_id=seat_id, user_id="u-new"),
        )
    finally:
        turns.read, turns._append_event = orig_read, orig_event
    reoffer = [sql for sql, _ in conn.queries if "UPDATE agents_debate.turns" in sql]
    assert len(reoffer) == 1 and "claimed_at = NULL" in reoffer[0]


# -- NEW-260: system.doctor reports runners, memory, remote_protocol & bridges -----------------


def test_doctor_reports_runners_memory_remote_protocol_and_bridges(monkeypatch):
    from agents_debate import db

    t1 = datetime(2026, 11, 22, 12, 0, 0, tzinfo=UTC)
    t2 = datetime(2026, 11, 22, 12, 0, 10, tzinfo=UTC)
    conn = FakeConn([[(["claude_code"], "1.0", t1, t1), (["claude_code", "a2a"], "1.0", t1, t2)]])

    @contextmanager
    def fake_connect():
        yield conn

    monkeypatch.setattr(db, "connect", fake_connect)
    monkeypatch.setattr(
        doctor, "identity_check", lambda _ctx: doctor.Check(name="identity", ok=True)
    )
    monkeypatch.setattr(
        doctor,
        "store_checks",
        lambda: [
            doctor.Check(name="database", ok=True),
            doctor.Check(name="schema", ok=True),
            doctor.Check(name="rls", ok=True),
        ],
    )
    monkeypatch.setattr(doctor, "memory_check", lambda _ctx: doctor.Check(name="memory", ok=True))
    monkeypatch.setenv("AD_MEMORY_PUBLIC_URL", "https://memory.example.test/")
    monkeypatch.delenv("AD_ENABLE_CODEX", raising=False)
    monkeypatch.delenv("AD_A2A_ALLOW_LOOPBACK", raising=False)
    monkeypatch.delenv("AD_SECRET_KEY", raising=False)

    report = doctor.doctor(make_ctx(), doctor.DoctorRequest())
    assert report.ok is True
    assert [c.name for c in report.checks] == ["identity", "database", "schema", "rls", "memory"]
    assert report.runners.online == 2
    assert report.runners.kinds == ["a2a", "claude_code"]
    assert report.runners.last_seen_at == t2
    assert report.runners.by_kind["claude_code"].online == 2
    assert report.runners.by_kind["claude_code"].enabled is True
    assert report.runners.by_kind["codex"].enabled is False
    assert report.runners.by_kind["codex"].online == 0
    assert report.runners.by_kind["a2a"].online == 1
    assert report.runners.by_kind["a2a"].enabled is False
    assert report.memory.ok is True
    assert report.memory.handshake_ok is True
    assert report.memory.contract_tools == 7
    assert report.memory.public_url == "https://memory.example.test"
    assert report.remote_protocol.protocol == "a2a/1.0 HTTP+JSON"
    assert report.remote_protocol.egress_guard is True
    assert report.remote_protocol.allow_loopback is False
    assert report.remote_protocol.credential_sealing_configured is False
    assert report.remote_protocol.runners_online == 1
    assert report.bridges.channels == ["feishu"]
    assert report.bridges.mode == "api_client"

    # Non-http AD_MEMORY_PUBLIC_URL is ignored, and store errors degrade runners cleanly.
    monkeypatch.setenv("AD_MEMORY_PUBLIC_URL", "javascript:alert(1)")
    assert doctor._public_memory_url() is None
    monkeypatch.setattr(db, "connect", lambda: (_ for _ in ()).throw(ApiError("STORE_UNAVAILABLE")))
    down = doctor.runners_status()
    assert down.online == 0 and down.kinds == [] and down.last_seen_at is None
