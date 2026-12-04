"""Recalled memory and remote seats (gate tier 2; plan row 8.2; design 11 sections 9.2 and 9.4).

With recalled memory present and ``memory.share_with_remote`` off (the default), no body the
A2A test server receives holds the recalled marker string; with sharing on, the remote's
opening body holds it (and no later one), the ``memory.recalled`` event and the result say so,
and one audit row records the act. ``tests/test_recall.py`` shows a local seat's opening gets it. A real runner process runs both debates
with the fake debater CLI of ``tests/runner/support.py``; the remote is the official-SDK server.
"""

import json
import signal
import time
import uuid

from agents_debate.identity import Platform
from agents_debate.memory import MemoryFrontDoor
from tests.a2a.test_a2a_live import check, register, remote, room  # noqa: F401 (fixtures)
from tests.integration.test_connected_seats import auth
from tests.runner.support import fake_cli, first_in_queue, one, start_runner, status
from tests.tier2 import requires_tier2

pytestmark = requires_tier2
MARKER = f"ZZ-RECALLED-{uuid.uuid4().hex[:8]}"


def debate(api, who, team: str, agent: str, share: bool) -> dict:
    body = {"topic": "Should remote agents join team debates?",
            "config": {"rounds": 3, "web_search": False,
                       "memory": {"share_with_remote": share}},
            "seats": [{"name": "Cy", "stance": "support", "kind": "claude_code"},
                      {"name": "Rex", "stance": "oppose", "kind": "a2a", "agent": agent}]}  # fmt: skip
    made = api.post(f"/ad/v1/w/{team}/debates", json=body, headers=auth(who.token)).json()
    started = api.post(f"/ad/v1/w/{team}/debates/{made['id']}/start", headers=auth(who.token))
    assert started.json()["status"] == "queued", started.text
    first_in_queue(made["id"])
    return made


def test_recalled_lines_reach_a_remote_seat_only_when_sharing_is_on(
    room, remote, tmp_path  # noqa: F811 (the fixtures imported above)
):
    api, a, _b, team = room
    earlier = str(uuid.uuid4())
    door = MemoryFrontDoor(Platform())
    for tool, arguments in (
        ("start_investigation", {"title": "Remote agents in team debates"}),
        ("record_finding", {"status": "decided", "detail": {},
                            "summary": f"[A1 agreed] Lin (support): {MARKER}"}),
    ):  # fmt: skip
        key = {"idempotency_key": f"ad:{earlier}:{tool}", "investigation_id": earlier}
        door.call(tool, a.token, team, {**arguments, **key})
    name = f"remote-{uuid.uuid4().hex[:6]}"
    assert register(api, a, team, name, remote.url).status_code == 201
    assert check(api, a, team, name).json()["status"] == "healthy"
    kept, shared = debate(api, a, team, name, False), debate(api, a, team, name, True)

    runner = start_runner(fake_cli(tmp_path, seconds=0.1), tmp_path / "runner.log",
                          kinds="claude_code,a2a")  # fmt: skip
    deadline = time.monotonic() + 300
    try:
        while {status(kept["id"])[0], status(shared["id"])[0]} != {"completed"}:
            assert time.monotonic() < deadline, (status(kept["id"]), status(shared["id"]))
            time.sleep(1)
    finally:
        runner.send_signal(signal.SIGTERM)
        runner.wait(timeout=60)

    def bodies(made: dict) -> list[str]:
        context = f"{made['id']}:{made['seats'][1]['id']}"
        return [json.dumps(s, ensure_ascii=False) for s in remote.state.sends
                if s["message"].get("contextId") == context]  # fmt: skip

    assert len(bodies(kept)) == 3 and not any(MARKER in body for body in bodies(kept))
    assert MARKER in bodies(shared)[0]  # the opening; later stages never repeat it
    assert not any(MARKER in body for body in bodies(shared)[1:])
    for made, on in ((kept, False), (shared, True)):
        event = one("SELECT payload FROM agents_debate.events WHERE debate_id = %s"
                    " AND type = 'memory.recalled'", made["id"])[0]  # fmt: skip
        assert event["investigations"] == [
            {"id": earlier, "title": "Remote agents in team debates"}
        ]
        assert event["shared_with_remote"] is on and MARKER in event["lines"][0]
        result = one("SELECT document FROM agents_debate.results WHERE debate_id = %s", made["id"])
        assert result[0]["memory"]["shared_with_remote"] is on
        audit = one("SELECT count(*) FROM agents_debate.audit_log WHERE target = %s"
                    " AND action = 'memory.share_with_remote_enabled'", made["id"])  # fmt: skip
        assert audit[0] == int(on)
