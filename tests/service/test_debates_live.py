"""The Wave 4 debate capabilities on real services (gate tier 2; plan Wave 4 check).

A creates a debate in team T; member B reads it; non-member C gets WORKSPACE_NOT_AVAILABLE;
only the host changes or deletes it, and only a draft changes; a repeated create returns the
same debate; and the CLI, HTTP and MCP faces return the same rows for one list.
"""

import json
import os
import subprocess
import sys

import anyio
import pytest
from fastapi.testclient import TestClient

from agents_debate.faces.http import create_app
from agents_debate.faces.mcp import UNTRUSTED
from agents_debate.migrate import discover
from agents_debate.service import control
from tests.service.support import join, new_team, person, serving
from tests.store.support import connect
from tests.tier2 import requires_tier2

pytestmark = requires_tier2
SEATS = [
    {"name": "Ana", "stance": "support", "kind": "claude_code"},
    {"name": "Ben", "stance": "oppose", "kind": "claude_code", "model": "sonnet"},
]


@pytest.fixture(scope="module")
def api():
    with TestClient(create_app()) as client:
        yield client


def auth(who) -> dict:
    return {"Authorization": f"Bearer {who.token}"}


def code_of(response) -> str:
    return response.json()["error"]["code"]


def create(api, who, ws="me", **fields):
    body = {"topic": "Should we adopt X?", "seats": SEATS, **fields}
    return api.post(f"/ad/v1/w/{ws}/debates", json=body, headers=auth(who))


def set_status(debate_id: str, status: str) -> None:
    with connect("owner") as conn:
        conn.execute(
            "UPDATE agents_debate.debates SET status = %s WHERE id = %s", (status, debate_id)
        )


def test_a_team_debate_is_shared_with_members_and_hidden_from_others(api):
    a, b, c = person(), person(), person()
    team = new_team(a)
    join(a, team, b)
    made = create(api, a, team)
    assert made.status_code == 201, made.text
    debate = made.json()
    assert made.headers["Location"] == f"/ad/v1/w/{team}/debates/{debate['id']}"
    assert (debate["workspace_id"], debate["status"], debate["language"]) == (team, "draft", "en")
    assert [s["name"] for s in debate["seats"]] == ["Ana", "Ben"] and debate["last_seq"] == 1
    assert debate["imported"] is False and debate["seats"][0]["imported_provider"] is None

    path = f"/ad/v1/w/{team}/debates/{debate['id']}"
    assert api.get(path, headers=auth(b)).json() == debate
    assert [
        d["id"] for d in api.get(f"/ad/v1/w/{team}/debates", headers=auth(b)).json()["items"]
    ] == [
        debate["id"]
    ]  # noqa: E501
    for response in (
        api.get(path, headers=auth(c)),
        api.get(f"/ad/v1/w/{team}/debates", headers=auth(c)),
    ):  # noqa: E501
        assert (response.status_code, code_of(response)) == (404, "WORKSPACE_NOT_AVAILABLE")

    refused = api.patch(path, json={"title": "B's"}, headers=auth(b))
    assert (refused.status_code, code_of(refused)) == (403, "HOST_REQUIRED")
    assert code_of(api.delete(path, headers=auth(b))) == "HOST_REQUIRED"
    changed = api.patch(path, json={"title": "Adopt X", "language": "zh"}, headers=auth(a)).json()
    assert (changed["title"], changed["language"], changed["last_seq"]) == ("Adopt X", "zh", 2)
    with connect("owner") as conn:
        events = conn.execute(
            "SELECT seq, type, actor_id, payload FROM agents_debate.events WHERE debate_id = %s"
            " ORDER BY seq",
            (debate["id"],),
        ).fetchall()
    assert events == [
        (1, "debate.created", a.user_id, {"status": "draft"}),
        (2, "debate.updated", a.user_id, {"fields": ["language", "title"]}),
    ]


def test_create_is_idempotent_and_refuses_what_cannot_run(api):
    a = person()
    first = api.post("/ad/v1/w/me/debates", json={"topic": "T", "seats": SEATS},
                     headers={**auth(a), "Idempotency-Key": "k-1"})  # fmt: skip
    again = create(api, a, idempotency_key="k-1", title="other")
    assert first.status_code == again.status_code == 201
    assert again.json()["id"] == first.json()["id"] and again.json()["title"] == ""
    assert create(api, a).json()["id"] != first.json()["id"]

    codex = create(api, a, seats=[*SEATS[:1], {**SEATS[1], "kind": "codex"}])
    assert (codex.status_code, code_of(codex)) == (503, "NO_RUNNER_FOR_KIND")
    started = create(api, a, start=True)
    assert started.status_code == 201 and started.json()["status"] == "queued"
    stop = api.post(f"/ad/v1/w/me/debates/{started.json()['id']}/stop", headers=auth(a))
    assert stop.json()["status"] == "stopped"  # nothing is left queued for a later runner test
    human = [*SEATS[:1], {**SEATS[1], "kind": "human", "model": None}]
    held = create(api, a, seats=human, start=True).json()  # its creator holds a human seat
    assert held["status"] == "queued" and held["seats"][1]["user_id"] == a.user_id
    api.post(f"/ad/v1/w/me/debates/{held['id']}/stop", headers=auth(a))
    lonely = create(api, a, seats=SEATS[:1])
    assert code_of(lonely) == "VALIDATION_ERROR"
    assert lonely.json()["error"]["details"]["fields"][0]["field"] == "seats"
    assert create(api, a, topic="我们是否应该迁移到 Rust？").json()["language"] == "zh"


def test_start_refuses_a_roster_the_engine_would_refuse_and_leaves_the_draft(api):
    """I-061: eight debaters, the design's count, are started; a ninth, written to the store
    directly (the service takes no such request), is refused by name with nothing queued and no
    event. The store's own CHECK keeps a brief within its limit, so that refusal is pinned in
    tests/test_shared_limits.py."""
    a = person()
    eight = [{"name": f"Seat {n}", "stance": "neutral", "kind": "human"} for n in range(8)]
    runs = create(api, a, seats=eight, start=True).json()
    assert runs["status"] == "queued" and len(runs["seats"]) == 8
    api.post(f"/ad/v1/w/me/debates/{runs['id']}/stop", headers=auth(a))  # nothing left queued

    ninth = create(api, a, seats=eight).json()
    with connect("owner") as conn:
        conn.execute(
            "INSERT INTO agents_debate.seats (tenant, debate_id, position, name, stance, kind,"
            " user_id) SELECT tenant, id, 8, 'Ninth', 'neutral', 'human', %s"
            " FROM agents_debate.debates WHERE id = %s",
            (a.user_id, ninth["id"]),
        )
    path = f"/ad/v1/w/me/debates/{ninth['id']}"
    assert len(api.get(path, headers=auth(a)).json()["seats"]) == 9
    refused = api.post(f"{path}/start", headers=auth(a))
    assert (refused.status_code, code_of(refused)) == (400, "VALIDATION_ERROR")
    assert refused.json()["error"]["details"] == {
        "fields": [{"field": "seats", "reason": "too_many", "limit": 8}]
    }
    after = api.get(path, headers=auth(a)).json()
    assert after["status"] == "draft" and after["last_seq"] == ninth["last_seq"]


def test_a_resume_back_to_the_queue_is_refused_while_ten_debates_are_queued(api):
    """R2 lenses:CRITIC-4: the limit was checked in debates.start alone, so a host passed ten
    queued debates with a pause, a start and a resume. Every debate here is stopped at the
    end: none is left queued for a later runner test."""
    a = person()
    drafts = [create(api, a).json() for _ in range(control.QUEUE_LIMIT + 1)]
    mine = [f"/ad/v1/w/me/debates/{d['id']}" for d in drafts]
    for path in mine[:-1]:
        assert api.post(f"{path}/start", headers=auth(a)).json()["status"] == "queued"
    paused = api.post(f"{mine[0]}/pause", headers=auth(a)).json()  # nine queued
    assert paused["status"] == "paused"
    assert api.post(f"{mine[-1]}/start", headers=auth(a)).json()["status"] == "queued"

    resumed = api.post(f"{mine[0]}/resume", headers=auth(a))  # an eleventh: refused as a start is

    assert (resumed.status_code, code_of(resumed)) == (429, "WORKSPACE_RUN_LIMIT")
    assert resumed.json()["error"]["details"] == {"queued": 10, "limit": 10}
    assert api.get(mine[0], headers=auth(a)).json()["status"] == "paused"
    for path in [*mine[:-1], mine[0], mine[-1]]:
        api.post(f"{path}/stop", headers=auth(a))


def test_a_start_is_refused_while_ten_debates_of_the_workspace_are_queued(api):
    """R1 lenses:ADSEC-1, ADENG-11: ``WORKSPACE_RUN_LIMIT`` is raised by ``debates.start`` once the
    workspace has ten debates queued (design 10 section 6), with nothing written to the draft;
    another workspace's queue is its own, and room comes back when a queued debate ends. Every
    debate started here is stopped at the end: none is left queued for a later runner test."""
    a, b = person(), person()
    drafts = [create(api, a).json() for _ in range(control.QUEUE_LIMIT + 1)]
    mine = [f"/ad/v1/w/me/debates/{d['id']}" for d in drafts]
    for path in mine[:-1]:
        assert api.post(f"{path}/start", headers=auth(a)).json()["status"] == "queued"

    refused = api.post(f"{mine[-1]}/start", headers=auth(a))

    assert (refused.status_code, code_of(refused)) == (429, "WORKSPACE_RUN_LIMIT")
    assert refused.json()["error"]["details"] == {"queued": 10, "limit": 10}
    after = api.get(mine[-1], headers=auth(a)).json()
    assert after["status"] == "draft" and after["last_seq"] == drafts[-1]["last_seq"]

    other = create(api, b, start=True)  # another workspace: a queue of its own
    assert other.status_code == 201 and other.json()["status"] == "queued"
    api.post(f"/ad/v1/w/me/debates/{other.json()['id']}/stop", headers=auth(b))

    stopped = api.post(f"{mine[0]}/stop", headers=auth(a))  # room again
    assert stopped.json()["status"] == "stopped"
    assert api.post(f"{mine[-1]}/start", headers=auth(a)).json()["status"] == "queued"
    for path in mine[1:]:  # the ten now queued
        api.post(f"{path}/stop", headers=auth(a))


def test_only_a_draft_changes_and_delete_leaves_one_audit_row(api):
    a = person()
    debate = create(api, a).json()
    path = f"/ad/v1/w/me/debates/{debate['id']}"
    set_status(debate["id"], "running")
    for response in (api.patch(path, json={"title": "x"}, headers=auth(a)),
                     api.delete(path, headers=auth(a))):  # fmt: skip
        assert (response.status_code, code_of(response)) == (409, "DEBATE_STATE_CONFLICT")
        assert response.json()["error"]["details"] == {"status": "running"}
    set_status(debate["id"], "completed")
    deleted = api.delete(path, headers=auth(a))
    assert deleted.status_code == 204 and deleted.content == b""
    assert code_of(api.get(path, headers=auth(a))) == "NOT_FOUND"
    with connect("owner") as conn:
        rows = conn.execute(
            "SELECT tenant, actor_user_id, action, request_id FROM agents_debate.audit_log"
            " WHERE target = %s",
            (debate["id"],),
        ).fetchall()
    assert len(rows) == 1 and rows[0][:3] == (a.user_id, a.user_id, "debate.deleted")
    assert rows[0][3].startswith("req_")


def test_list_pages_with_a_cursor_and_filters(api):
    a = person()
    ids = [create(api, a, title=f"d{i}").json()["id"] for i in range(3)]
    set_status(ids[0], "completed")
    first = api.get("/ad/v1/w/me/debates?limit=2", headers=auth(a)).json()
    assert [d["id"] for d in first["items"]] == ids[:0:-1] and first["next_cursor"]
    rest = api.get(f"/ad/v1/w/me/debates?limit=2&cursor={first['next_cursor']}", headers=auth(a))
    assert [d["id"] for d in rest.json()["items"]] == ids[:1] and rest.json()["next_cursor"] is None
    drafts = api.get("/ad/v1/w/me/debates?status=draft&mine=true", headers=auth(a)).json()
    assert {d["id"] for d in drafts["items"]} == set(ids[1:])
    assert code_of(api.get("/ad/v1/w/me/debates?cursor=bad", headers=auth(a))) == "VALIDATION_ERROR"


def test_doctor_and_ready_report_the_store_and_fail_closed_without_rls(api):
    who = person()
    report = api.get("/ad/v1/doctor", headers=auth(who)).json()
    assert report["ok"] is True
    assert [c["name"] for c in report["checks"]] == [
        "identity",
        "database",
        "schema",
        "rls",
        "memory",
    ]
    assert api.get("/ready").json() == {"status": "ready"}
    with connect("owner") as conn:
        conn.execute("ALTER TABLE agents_debate.debates DISABLE ROW LEVEL SECURITY")
    try:
        ready = api.get("/ready")
        assert (ready.status_code, ready.json()["reason"]) == (503, "rls_unbound")
        checks = api.get("/ad/v1/doctor", headers=auth(who)).json()["checks"]
        assert checks[-2] == {"name": "rls", "ok": False, "cause": "rls_unbound"}
    finally:
        with connect("owner") as conn:
            conn.execute("ALTER TABLE agents_debate.debates ENABLE ROW LEVEL SECURITY")
    assert api.get("/ready").status_code == 200
    with connect("owner") as conn:
        conn.execute("COMMENT ON SCHEMA agents_debate IS '0000_older.sql'")
    try:
        assert api.get("/ready").json() == {"status": "not_ready", "reason": "schema_behind"}
    finally:
        with connect("owner") as conn:
            conn.execute(f"COMMENT ON SCHEMA agents_debate IS '{max(discover())}'")


async def listed(session, workspace: str) -> tuple[list, dict]:
    await session.initialize()
    tools = (await session.list_tools()).tools
    bad = await session.call_tool("debate_list", {"workspace_id": workspace, "limit": 201})
    error = bad.structuredContent["error"]
    assert bad.isError and error["code"] == "VALIDATION_ERROR"
    assert error["details"]["fields"] == [{"field": "limit", "reason": "too_large"}]
    result = await session.call_tool("debate_list", {"workspace_id": workspace})
    assert not result.isError, result.content
    return tools, result.structuredContent


async def mcp_list(url: str, token: str, workspace: str) -> tuple[list, dict]:
    """Over the API's streamable HTTP endpoint."""
    import httpx
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    http = httpx.AsyncClient(headers={"Authorization": f"Bearer {token}"}, trust_env=False)
    async with http, streamable_http_client(f"{url}/ad/v1/mcp/", http_client=http) as streams:
        async with ClientSession(streams[0], streams[1]) as session:
            return await listed(session, workspace)


async def stdio_list(env: dict, workspace: str) -> tuple[list, dict]:
    """Over ``agents-debate mcp serve``, a thin client of the HTTP API."""
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    server = StdioServerParameters(
        command=sys.executable, args=["-m", "agents_debate", "mcp", "serve"], env=env
    )
    async with stdio_client(server) as (read, write):
        async with ClientSession(read, write) as session:
            return await listed(session, workspace)


def test_cli_http_and_mcp_return_the_same_rows(api):
    a = person()
    team = new_team(a)
    for title in ("one", "two"):
        create(api, a, team, title=title)
    by_http = api.get(f"/ad/v1/w/{team}/debates", headers=auth(a)).json()
    with serving() as url:
        env = {**os.environ, "AGENTS_DEBATE_URL": url, "AGENTS_MEMORY_API_KEY": a.token}
        done = subprocess.run(
            [sys.executable, "-m", "agents_debate", "--json", "--workspace", team, "debates", "list"],
            capture_output=True, text=True, timeout=60, env=env,
        )  # fmt: skip
        tools, by_mcp = anyio.run(mcp_list, url, a.token, team)
        stdio_tools, by_stdio = anyio.run(stdio_list, env, team)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == by_http == by_mcp == by_stdio
    assert [tool.name for tool in stdio_tools] == [tool.name for tool in tools]
    names = {tool.name: tool for tool in tools}
    assert set(names) == {
        "debate_create",
        "debate_list",
        "debate_get",
        "debate_update",
        "debate_doctor",
        "debate_events",
        "debate_start",
        "debate_pause",
        "debate_resume",
        "debate_stop",
        "debate_intervene",
        "debate_seat_assign",
        "debate_turn_next",
        "debate_turn_submit",
        "debate_turn_decline",
        "debate_agent_register",
        "debate_agent_list",
        "debate_agent_get",
        "debate_agent_check",
        "debate_result",
        "debate_ledger",
        "debate_publish_memory",
    }
    assert names["debate_list"].description.endswith(UNTRUSTED)
    assert names["debate_ledger"].description.endswith(UNTRUSTED)
    assert "workspace_id" in names["debate_get"].inputSchema["properties"]
