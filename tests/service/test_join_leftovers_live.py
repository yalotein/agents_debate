"""Tier-2 live tests for Join row J.1 backend leftovers on real Postgres and agents_memory.

Covers NEW-259 (agents.remove refused with AGENT_IN_USE while seated in draft/live debates,
allowed after end), NEW-252 (debates.update keeps human seat holders), NEW-253 (debates.list
round, rounds and seats_by_kind), and NEW-260 (system.doctor runners via ad_runners definer,
memory handshake, remote_protocol and bridges; ad_app keeps zero direct grants on runners).
"""

from __future__ import annotations

import uuid

import psycopg
import pytest
from fastapi.testclient import TestClient

from agents_debate.faces.http import create_app
from tests.service.support import join, new_team, person
from tests.store.support import connect
from tests.tier2 import requires_tier2

pytestmark = requires_tier2


@pytest.fixture(scope="module")
def room():
    a, b = person(), person()
    team = new_team(a)
    join(a, team, b)
    with TestClient(create_app()) as api:
        yield api, a, b, team


def auth(who) -> dict[str, str]:
    return {"Authorization": f"Bearer {who.token}"}


def test_agent_remove_is_refused_while_seated_and_allowed_after_end(room):
    api, a, _b, team = room
    name = f"in-use-{uuid.uuid4().hex[:6]}"
    made = api.post(f"/ad/v1/w/{team}/agents", json={"name": name}, headers=auth(a))
    assert made.status_code == 201, made.text
    debate = api.post(
        f"/ad/v1/w/{team}/debates",
        headers=auth(a),
        json={
            "title": "Agent lock test",
            "topic": "Should agents in use stay?",
            "seats": [
                {"name": "Ada", "stance": "support", "kind": "connected", "agent": name},
                {"name": "Ben", "stance": "oppose", "kind": "claude_code"},
            ],
        },
    ).json()

    refused = api.delete(f"/ad/v1/w/{team}/agents/{name}", headers=auth(a))
    assert refused.status_code == 409
    err = refused.json()["error"]
    assert err["code"] == "AGENT_IN_USE"
    assert err["details"] == {
        "debates": [{"id": debate["id"], "title": "Agent lock test", "status": "draft"}]
    }

    assert (
        api.post(f"/ad/v1/w/{team}/debates/{debate['id']}/start", headers=auth(a)).status_code
        == 200
    )
    queued = api.delete(f"/ad/v1/w/{team}/agents/{name}", headers=auth(a))
    assert queued.status_code == 409
    assert queued.json()["error"]["details"]["debates"][0]["status"] == "queued"

    assert (
        api.post(f"/ad/v1/w/{team}/debates/{debate['id']}/stop", headers=auth(a)).status_code == 200
    )
    removed = api.delete(f"/ad/v1/w/{team}/agents/{name}", headers=auth(a))
    assert removed.status_code == 204


def test_debates_update_keeps_human_holders_and_list_reports_rounds_and_kinds(room):
    api, a, b, team = room
    made = api.post(
        f"/ad/v1/w/{team}/debates",
        headers=auth(a),
        json={
            "topic": "Should drafts keep human holders?",
            "config": {"rounds": 4},
            "seats": [
                {"name": "Ana", "stance": "support", "kind": "claude_code"},
                {"name": "Bo", "stance": "oppose", "kind": "human"},
                {"name": "Judge", "stance": "judge", "kind": "claude_code"},
            ],
        },
    ).json()
    debate_id = made["id"]
    bo = next(s for s in made["seats"] if s["name"] == "Bo")
    assert bo["user_id"] == a.user_id

    # Assign Bo to member B, then update seats keeping Bo and adding Cara.
    assigned = api.put(
        f"/ad/v1/w/{team}/debates/{debate_id}/seats/{bo['id']}/assignee",
        json={"user_id": b.user_id},
        headers=auth(a),
    )
    assert assigned.status_code == 200
    updated = api.patch(
        f"/ad/v1/w/{team}/debates/{debate_id}",
        headers=auth(a),
        json={
            "seats": [
                {"name": "Ana", "stance": "support", "kind": "claude_code"},
                {"name": "Bo", "stance": "oppose", "kind": "human", "role": "updated role"},
                {"name": "Cara", "stance": "neutral", "kind": "human"},
                {"name": "Judge", "stance": "judge", "kind": "claude_code"},
            ]
        },
    ).json()
    holders = {s["name"]: s["user_id"] for s in updated["seats"]}
    assert holders["Bo"] == b.user_id and holders["Cara"] == a.user_id and holders["Ana"] is None

    # Release Bo and update again: released seat stays None.
    bo_after = next(s for s in updated["seats"] if s["name"] == "Bo")
    assert (
        api.put(
            f"/ad/v1/w/{team}/debates/{debate_id}/seats/{bo_after['id']}/assignee",
            json={"release": True},
            headers=auth(a),
        ).status_code
        == 200
    )
    again = api.patch(
        f"/ad/v1/w/{team}/debates/{debate_id}",
        headers=auth(a),
        json={
            "seats": [
                {"name": "Ana", "stance": "support", "kind": "claude_code"},
                {"name": "Bo", "stance": "oppose", "kind": "human"},
                {"name": "Judge", "stance": "judge", "kind": "claude_code"},
            ]
        },
    ).json()
    assert next(s for s in again["seats"] if s["name"] == "Bo")["user_id"] is None

    # NEW-253: debates.list and debates.get both report round, rounds and seats_by_kind.
    assert (again["round"], again["rounds"]) == (0, 4)
    assert again["seats_by_kind"] == {"claude_code": 2, "human": 1}
    listed = api.get(f"/ad/v1/w/{team}/debates", headers=auth(a)).json()["items"]
    entry = next(item for item in listed if item["id"] == debate_id)
    assert (entry["round"], entry["rounds"]) == (0, 4)
    assert entry["seats_by_kind"] == {"claude_code": 2, "human": 1}


def test_doctor_reports_live_runners_memory_and_remote_protocol_without_direct_grant(room):
    api, a, _b, _team = room
    runner_id = f"doc-test-{uuid.uuid4().hex[:8]}"
    with connect("AD_RUNNER_DSN") as conn:
        conn.execute(
            "SELECT agents_debate.ad_runner_seen(%s, %s, %s, %s)",
            (runner_id, ["claude_code", "a2a"], "1.0.0", "secret-internal-host"),
        )
    try:
        report = api.get("/ad/v1/doctor", headers=auth(a)).json()
        assert report["ok"] is True
        assert "secret-internal-host" not in str(report) and runner_id not in str(report)
        assert report["runners"]["online"] >= 1
        assert {"claude_code", "a2a"} <= set(report["runners"]["kinds"])
        assert report["runners"]["by_kind"]["claude_code"]["online"] >= 1
        assert report["runners"]["by_kind"]["a2a"]["online"] >= 1
        assert report["runners"]["last_seen_at"] is not None
        assert report["memory"]["ok"] is True
        assert report["memory"]["handshake_ok"] is True
        assert report["memory"]["contract_tools"] == 7
        assert report["remote_protocol"]["protocol"] == "a2a/1.0 HTTP+JSON"
        assert report["remote_protocol"]["egress_guard"] is True
        assert report["remote_protocol"]["runners_online"] >= 1
        assert report["bridges"] == {"channels": ["feishu"], "mode": "api_client"}
        with connect("AD_DSN") as conn, pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute("SELECT * FROM agents_debate.runners")  # ad_app keeps zero direct grants
    finally:
        with connect("owner") as conn:
            conn.execute("DELETE FROM agents_debate.runners WHERE id = %s", (runner_id,))
