"""One scenario through each face on real services (plan row 4.5; design 20 section 8.2).

Gate tier 2: the throwaway Postgres, the agents_memory platform and one AD API process. The
same Wave 4 scenario is played over HTTP, through the CLI as a subprocess with ``--json``, and
through an MCP client: A creates a debate in team T, member B reads it, non-member C gets
``WORKSPACE_NOT_AVAILABLE``, only the host changes it. The three answers are equal once ids
and times are removed, and the three faces list the same rows. Identity reads return equal
bodies on HTTP and the CLI and are no MCP tool; delete is not on MCP either. Last, A removes B
and B's next request on every face is refused while the API keeps running. Nothing runs a
debate in Wave 4: Wave 5 adds the turns, with the test playing the seats.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import anyio
import httpx

from agents_debate.service.registry import BY_ID, CAPS
from tests.service.support import Person, join, new_team, person, serving
from tests.tier2 import requires_tier2

pytestmark = requires_tier2
SEATS = [
    {"name": "Ana", "stance": "support", "kind": "claude_code"},
    {"name": "Ben", "stance": "oppose", "kind": "claude_code", "model": "sonnet"},
]
POSITIONAL = {"topic", "debate_id", "user_id"}  # the CLI takes these as words, not flags
Face = Callable[..., Any]  # (capability id, person, workspace, **fields) -> body or Refused


class Refused(str):
    """An error envelope, reduced to its code."""


def path_of(cap_id: str, ws: str, fields: dict) -> tuple[str, str, dict]:
    method, path = BY_ID[cap_id].http  # type: ignore[misc]
    rest = dict(fields)
    path = path.replace("{ws}", ws)
    for name in POSITIONAL & set(rest):
        if f"{{{name}}}" in path:
            path = path.replace(f"{{{name}}}", str(rest.pop(name)))
    return method, path, rest


def http_face(url: str) -> Face:
    def call(cap_id: str, who: Person, ws: str, **fields: Any) -> Any:
        method, path, rest = path_of(cap_id, ws, fields)
        query = method in ("GET", "DELETE")
        answer = httpx.request(
            method,
            url + path,
            params=rest if query else None,
            json=None if query else rest,
            headers={"Authorization": f"Bearer {who.token}"},
            timeout=30,
            trust_env=False,
        )
        if answer.status_code >= 400:
            return Refused(answer.json()["error"]["code"])
        return answer.json() if answer.content else None

    return call


def cli_face(url: str, home: Path) -> Face:
    def call(cap_id: str, who: Person, ws: str, **fields: Any) -> Any:
        cap = BY_ID[cap_id]
        words = [sys.executable, "-m", "agents_debate", "--json", "--workspace", ws,
                 *cap.cli.split()]  # type: ignore[union-attr]  # fmt: skip
        for name, value in fields.items():
            if name in POSITIONAL:
                words.append(str(value))
            elif name == "seats":
                for seat in value:  # NAME:STANCE:KIND[:MODEL], in the order SEATS holds them
                    words += ["--seat", ":".join(seat.values())]
            else:
                words += ["--" + name.replace("_", "-"), str(value)]
        if cap.destructive:
            words.append("--yes")
        env = {**os.environ, "HOME": str(home), "AGENTS_DEBATE_URL": url,
               "AGENTS_MEMORY_API_KEY": who.token}  # fmt: skip
        env.pop("AGENTS_MEMORY_WORKSPACE_ID", None)
        done = subprocess.run(words, capture_output=True, text=True, timeout=60, env=env,
                              stdin=subprocess.DEVNULL)  # fmt: skip
        if done.returncode != 0:
            assert done.stdout, done.stderr
            return Refused(json.loads(done.stdout)["error"]["code"])
        return json.loads(done.stdout) if done.stdout.strip() else None

    return call


async def mcp_session(url: str, who: Person, work: Callable[[Any], Any]) -> Any:
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    http = httpx.AsyncClient(headers={"Authorization": f"Bearer {who.token}"}, trust_env=False)
    async with http, streamable_http_client(f"{url}/ad/v1/mcp/", http_client=http) as streams:
        async with ClientSession(streams[0], streams[1]) as session:
            await session.initialize()
            return await work(session)


def mcp_face(url: str) -> Face:
    def call(cap_id: str, who: Person, ws: str, **fields: Any) -> Any:
        name = BY_ID[cap_id].mcp or cap_id.replace(".", "_")  # no tool: the server says so

        async def work(session: Any) -> Any:
            result = await session.call_tool(name, {**fields, "workspace_id": ws})
            if result.isError:
                return Refused(result.structuredContent["error"]["code"])
            return result.structuredContent or None

        return anyio.run(mcp_session, url, who, work)

    return call


def bare(value: Any) -> Any:
    """A document without ids and times, so answers from different debates compare."""
    if isinstance(value, dict):
        return {k: bare(v) for k, v in value.items() if k != "id" and not k.endswith("_at")}
    if isinstance(value, list):
        return [bare(item) for item in value]
    return value


def play(face: Face, a: Person, b: Person, c: Person, team: str) -> dict:
    """Create, read, refuse, update: the Wave 4 scenario on one face."""
    made = face("debates.create", a, team, topic="Should we adopt X?", seats=SEATS, title="X")
    assert isinstance(made, dict), made
    ref = {"debate_id": made["id"]}
    assert face("debates.get", b, team, **ref) == made
    assert face("debates.get", c, team, **ref) == "WORKSPACE_NOT_AVAILABLE"
    assert face("debates.list", c, team) == "WORKSPACE_NOT_AVAILABLE"
    assert face("debates.update", b, team, **ref, title="B's") == "HOST_REQUIRED"
    changed = face("debates.update", a, team, **ref, title="Adopt X", language="zh")
    assert (changed["title"], changed["language"], changed["last_seq"]) == ("Adopt X", "zh", 2)
    assert face("debates.get", b, team, **ref) == changed
    return {"made": made, "changed": changed}


def test_one_scenario_through_each_face(tmp_path):
    a, b, c = person(), person(), person()
    team = new_team(a)
    join(a, team, b)
    with serving() as url:  # one AD API process for the whole test: nothing restarts
        faces = {"http": http_face(url), "cli": cli_face(url, tmp_path), "mcp": mcp_face(url)}
        runs = {name: play(face, a, b, c, team) for name, face in faces.items()}
        assert bare(runs["http"]) == bare(runs["cli"]) == bare(runs["mcp"])
        ids = {name: run["made"]["id"] for name, run in runs.items()}

        lists = [face("debates.list", who, team) for face in faces.values() for who in (a, b)]
        assert all(listed == lists[0] for listed in lists), lists
        assert [d["id"] for d in lists[0]["items"]] == [ids["mcp"], ids["cli"], ids["http"]]

        # Identity: equal on HTTP and the CLI, and no MCP tool (ruling B1).
        for cap_id, ws in (("auth.whoami", "me"), ("workspaces.list", "me"),
                           ("members.list", team)):  # fmt: skip
            by_http = faces["http"](cap_id, a, ws)
            assert isinstance(by_http, dict) and by_http == faces["cli"](cap_id, a, ws), cap_id
            assert faces["mcp"](cap_id, a, ws) == "NOT_FOUND", cap_id
        tools = anyio.run(mcp_session, url, a, lambda s: s.list_tools())
        assert {tool.name for tool in tools.tools} == {cap.mcp for cap in CAPS if cap.mcp}

        # Delete is the host's, on HTTP and the CLI; on MCP it is no tool (administration).
        for name in ("http", "cli"):
            ref = {"debate_id": ids[name]}
            assert faces[name]("debates.delete", b, team, **ref) == "HOST_REQUIRED"
            assert faces[name]("debates.delete", a, team, **ref) is None
            assert faces[name]("debates.get", a, team, **ref) == "NOT_FOUND"
        assert faces["mcp"]("debates.delete", a, team, debate_id=ids["mcp"]) == "NOT_FOUND"
        left = {name: face("debates.list", b, team) for name, face in faces.items()}
        assert [d["id"] for d in left["cli"]["items"]] == [ids["mcp"]]
        assert left["http"] == left["cli"] == left["mcp"]

        # A removes B; B's very next request is refused on every face, with no restart.
        assert faces["cli"]("members.remove", a, team, user_id=b.user_id) is None
        for name, face in faces.items():
            assert face("debates.get", b, team, debate_id=ids["mcp"]) == (
                "WORKSPACE_NOT_AVAILABLE"
            ), name
        assert faces["http"]("debates.get", a, team, debate_id=ids["mcp"])["id"] == ids["mcp"]


async def stdio_get(env: dict, workspace: str, debate_id: str) -> dict:
    """``debate_get`` over ``agents-debate mcp serve`` (stdio), a thin client of the HTTP API."""
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    server = StdioServerParameters(
        command=sys.executable, args=["-m", "agents_debate", "mcp", "serve"], env=env
    )
    async with stdio_client(server) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(
                "debate_get", {"workspace_id": workspace, "debate_id": debate_id}
            )
            assert not result.isError, result.content
            return result.structuredContent


def test_a_queued_debate_says_why_it_waits_on_every_face(tmp_path):
    """I-088 (NEW-697): two debates running in a workspace and a third queued. The third's output
    names the cap on HTTP, the CLI and MCP alike (both MCP transports), from the count the claim
    keeps (migration 0009): a place is a debate running or paused that a live runner holds. A
    pause does not free the place while the runner holds the debate; the stop of the paused one
    ends it there, and the next read of the queued debate names a runner. A running and a paused
    debate name nothing. Every debate is ended at the end: none is left for a later runner test."""
    from tests.store.support import connect

    a = person()
    team = new_team(a)
    with serving() as url:
        faces = {"http": http_face(url), "cli": cli_face(url, tmp_path), "mcp": mcp_face(url)}
        env = {**os.environ, "AGENTS_DEBATE_URL": url, "AGENTS_MEMORY_API_KEY": a.token}
        made = [
            faces["http"]("debates.create", a, team, topic=f"Queued behind {n}?", seats=SEATS)
            for n in range(3)
        ]
        try:
            for debate in made:  # a place is free: each waits for a runner alone
                started = faces["http"]("debates.start", a, team, debate_id=debate["id"])
                assert (started["status"], started["waiting_for"]) == ("queued", "runner")
            with connect("owner") as conn:  # two taken by runners: held by a lease that stands
                conn.execute(
                    "UPDATE agents_debate.debates SET status = 'running', runner_id = %s,"
                    " lease_until = now() + interval '10 minutes', started_at = now()"
                    " WHERE id = ANY(%s)",
                    ("face-runner", [debate["id"] for debate in made[:2]]),
                )
            third = {"debate_id": made[2]["id"]}
            for name, face in faces.items():
                waiting = face("debates.get", a, team, **third)
                assert (waiting["status"], waiting["waiting_for"]) == (
                    "queued", "workspace_running_cap"
                ), name  # fmt: skip
                running = face("debates.get", a, team, debate_id=made[0]["id"])
                assert (running["status"], running["waiting_for"]) == ("running", None), name
            over_stdio = anyio.run(stdio_get, env, team, third["debate_id"])
            assert over_stdio["waiting_for"] == "workspace_running_cap"
            answers = [face("debates.get", a, team, **third) for face in faces.values()]
            assert all(bare(answer) == bare(over_stdio) for answer in answers)

            paused = faces["http"]("debates.pause", a, team, debate_id=made[1]["id"])
            assert (paused["status"], paused["waiting_for"]) == ("paused", None)
            # The runner has not let go of the paused one: its place is held.
            assert faces["mcp"]("debates.get", a, team, **third)["waiting_for"] == (
                "workspace_running_cap"
            )
            assert faces["cli"]("debates.stop", a, team, debate_id=made[1]["id"])["status"] == (
                "stopped"
            )  # a paused one ends now
            for name, face in faces.items():
                assert face("debates.get", a, team, **third)["waiting_for"] == "runner", name
        finally:
            # The seeded runner ends its debate, as the store sees it.
            with connect("owner") as conn:
                conn.execute(
                    "UPDATE agents_debate.debates SET status = 'failed', runner_id = NULL,"
                    " lease_until = NULL, ended_at = now() WHERE id = ANY(%s)"
                    " AND status IN ('queued', 'running', 'paused') RETURNING id",
                    ([debate["id"] for debate in made],),
                )
