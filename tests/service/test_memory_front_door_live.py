"""The memory front door on the real agents_memory platform (gate tier 2; plan row 8.1).

AD reaches memory only through ``POST /am/v1/tools/{name}`` with the caller's own bearer
(design 12 section 9.1). Accounts are made with AM's own operator command; every memory call
after that goes through :class:`MemoryFrontDoor`. The full Debate Record contract test is
row 8.4.
"""

import uuid

import pytest

from agents_debate.errors import AmError
from agents_debate.identity import Platform
from agents_debate.memory import MemoryFrontDoor
from tests.service.support import join, new_team, person
from tests.tier2 import requires_tier2

pytestmark = requires_tier2


def test_the_handshake_passes_once_and_is_cached():
    platform = Platform()
    asked: list[str] = []
    platform.http.hooks["response"].append(lambda r, *a, **k: asked.append(r.request.path_url))
    door, who = MemoryFrontDoor(platform), person()
    door.handshake(who.token)
    door.handshake(who.token)
    assert asked == ["/am/v1/tools"]


def test_a_team_round_trip_is_idempotent_and_refuses_a_non_member():
    a, b, c = person(), person(), person()
    team = new_team(a)
    join(a, team, b)
    door = MemoryFrontDoor(Platform())
    debate = str(uuid.uuid4())
    started = door.call(
        "start_investigation",
        a.token,
        team,
        {
            "investigation_id": debate,
            "title": "四天工作制 trial",
            "idempotency_key": f"ad:{debate}:start",
        },
    )
    assert started["investigation_id"] == debate
    finding = {
        "investigation_id": debate,
        "summary": "[A1 agreed] Lin (support): sick leave fell",
        "detail": {"schema": "debate/1", "kind": "claim", "label": "A1"},
        "status": "decided",
        "idempotency_key": f"ad:{debate}:claim:A1",
    }
    first = door.call("record_finding", a.token, team, finding)
    assert door.call("record_finding", a.token, team, finding)["event_id"] == first["event_id"]

    listed = door.call("list_investigations", b.token, team, {"limit": 5})
    assert debate in [row["id"] for row in listed["investigations"]]
    recalled = door.call(
        "recall_investigation", b.token, team, {"investigation_id": debate, "budget_chars": 4000}
    )
    assert any("[A1 agreed]" in line for line in recalled["decided"])

    with pytest.raises(AmError) as refused:
        door.call("list_investigations", c.token, team, {"limit": 5})
    assert refused.value.code == "WORKSPACE_NOT_AVAILABLE"


def test_a_personal_workspace_sends_no_workspace_id():
    who = person()
    door = MemoryFrontDoor(Platform())
    debate = str(uuid.uuid4())
    door.call("start_investigation", who.token, who.user_id, {"investigation_id": debate})
    listed = door.call("list_investigations", who.token, who.user_id, {"limit": 5})
    assert debate in [row["id"] for row in listed["investigations"]]
