"""Pull seats on real services (rescue row 5.5; design 11 section 9.3, design 12 TB3, B5, B17).

The API runs in process and a real runner process runs the debate (the fake debater CLI of
``tests/runner/support.py`` only answers its read canary: no seat here runs a local CLI). The
test plays both seats itself (E16): a ``connected`` seat with a seat token, and a ``human``
seat that its host gave to member B, who answers with B's own session. A second
``turns.next`` rotates the turn token; a speech over 64 KiB in UTF-8 is refused before it reaches
the store; a double submit makes one speech; a seat token opens the
three turn routes and nothing else, on HTTP and MCP; removing the agent's owner from the team
stops the token on its next call. Gate tier 2 only.
"""

import signal
import time
import uuid

from agents_debate.identity import Platform
from agents_debate.service.registry import CAPS
from agents_debate.web_session import forward
from tests.runner.support import events, fake_cli, one, start_runner, status
from tests.tier2 import requires_tier2

pytestmark = requires_tier2
TURN_ROUTES = {"turns.next", "turns.submit", "turns.decline"}


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def code_of(response) -> str:
    return response.json()["error"]["code"]


def agent_with_token(api, who, team: str, name: str) -> str:
    made = api.post(f"/ad/v1/w/{team}/agents", json={"name": name}, headers=auth(who.token))
    assert made.status_code == 201, made.text
    minted = api.post(f"/ad/v1/w/{team}/agents/{name}/tokens", headers=auth(who.token))
    assert minted.status_code == 201, minted.text
    token = minted.json()["token"]
    assert token.startswith("sk_ad_seat_")
    listed = api.get(f"/ad/v1/w/{team}/agents/{name}/tokens", headers=auth(who.token))
    assert token not in listed.text and listed.json()["items"][0]["prefix"] == token[11:19]
    return token


def take(api, team: str, credential: str, **fields):
    return api.post(f"/ad/v1/w/{team}/turns/next", json=fields, headers=auth(credential))


def answer(api, team: str, credential: str, turn: dict, text: str):
    return api.post(f"/ad/v1/w/{team}/turns/{turn['turn_id']}/speech",
                    json={"turn_token": turn["turn_token"], "text": text},
                    headers=auth(credential))  # fmt: skip


def test_a_connected_and_a_human_seat_are_played_through_the_turn_routes(room, tmp_path):
    api, a, b, team = room
    token = agent_with_token(api, a, team, "a-box")
    body = {
        "topic": "Should seats pull their turns?",
        "seats": [{"name": "Ada", "stance": "support", "kind": "connected", "agent": "a-box"},
                  {"name": "Bo", "stance": "oppose", "kind": "human"}],
        "config": {"rounds": 3, "web_search": False},
    }  # fmt: skip
    made = api.post(f"/ad/v1/w/{team}/debates", json=body, headers=auth(a.token)).json()
    debate, human = made["id"], made["seats"][1]
    assert human["user_id"] == a.user_id  # a human seat starts with its creator
    seat_path = f"/ad/v1/w/{team}/debates/{debate}/seats/{human['id']}/assignee"
    taken = api.put(seat_path, json={}, headers=auth(b.token))  # A holds it: not hers to take
    assert (taken.status_code, code_of(taken)) == (409, "SEAT_TAKEN")
    given = api.put(seat_path, json={"user_id": b.user_id}, headers=auth(a.token))  # the host
    assert given.json()["seats"][1]["user_id"] == b.user_id
    assert api.post(f"/ad/v1/w/{team}/debates/{debate}/start",
                    headers=auth(a.token)).json()["status"] == "queued"  # fmt: skip
    assert take(api, team, token).status_code == 204  # nothing offered yet

    runner = start_runner(fake_cli(tmp_path, seconds=0.1), tmp_path / "runner.log")
    rotated = doubled = False
    deadline = time.monotonic() + 240
    try:
        while status(debate)[0] != "completed":
            assert time.monotonic() < deadline, status(debate)
            mine = take(api, team, token, wait_s=2)
            if mine.status_code == 200:
                turn = mine.json()
                assert turn["seat"] == "Ada" and turn["instruction"] and turn["kind"] == "connected"
                if not rotated:  # B17: a lost reply costs nothing; the old token is dead
                    again = take(api, team, token).json()
                    assert again["turn_id"] == turn["turn_id"]
                    old = answer(api, team, token, turn, "stale")
                    assert (old.status_code, code_of(old)) == (403, "SEAT_NOT_YOURS")
                    turn, rotated = again, True
                    too_long = answer(api, team, token, turn, "论" * 30000)  # 90 KB in UTF-8
                    assert (too_long.status_code, code_of(too_long)) == (400, "VALIDATION_ERROR")
                assert answer(api, team, token, turn, "Pull seats keep NAT out.").status_code == 200
                # R2 lenses:ADENG-22: the same speech sent again (its answer was lost) is stored
                again = answer(api, team, token, turn, "Pull seats keep NAT out.")
                assert (again.status_code, again.json()["status"]) == (200, "submitted")
                if not doubled:
                    twice = answer(api, team, token, turn, "Again.")
                    assert (twice.status_code, code_of(twice)) == (409, "TURN_ALREADY_CLOSED")
                    doubled = True
            hers = take(api, team, b.token, debate_id=debate)
            if hers.status_code == 200:
                turn = hers.json()
                assert turn["seat"] == "Bo" and turn["kind"] == "human"
                too_long = answer(api, team, b.token, turn, "x" * 8001)
                assert code_of(too_long) == "VALIDATION_ERROR"
                assert answer(api, team, b.token, turn, "People pull too.").status_code == 200
    finally:
        runner.send_signal(signal.SIGTERM)
        runner.wait(timeout=60)

    assert status(debate) == ("completed", "max_rounds")
    assert events(debate, "speech.accepted") == 6 and events(debate, "turn.offered") == 6
    assert events(debate, "turn.claimed") == 6
    accepted = one("SELECT count(*) FROM agents_debate.turns WHERE debate_id = %s"
                   " AND status = 'accepted' AND text = 'Again.'", debate)[0]  # fmt: skip
    assert accepted == 0  # the second submit made no speech
    result = api.get(f"/ad/v1/w/{team}/debates/{debate}/result", headers=auth(b.token))
    assert result.status_code == 200 and result.json()["status"] == "completed"
    assert result.json()["synthesis"]["reason"] == "JUDGE_ABSENT"  # no judge seat (F20)


def _route(cap, team: str) -> tuple[str, str]:
    method, path = cap.http
    for name in ("debate_id", "seat_id", "turn_id", "token_id"):
        path = path.replace(f"{{{name}}}", str(uuid.uuid4()))
    path = path.replace("{agent_id}", "a-box").replace("{invite_id}", "x")
    return method, path.replace("{ws}", team).replace("{user_id}", "u").replace("{key_id}", "k")


def test_a_seat_token_opens_the_three_turn_routes_and_nothing_else(room):
    api, a, _b, team = room
    token = agent_with_token(api, a, team, f"probe-{uuid.uuid4().hex[:6]}")
    for cap in CAPS:
        if cap.http is None or cap.permission == "public":
            continue
        method, path = _route(cap, team)
        answered = api.request(method, path, json={} if method != "GET" else None,
                               headers=auth(token))  # fmt: skip
        if cap.id in TURN_ROUTES:
            assert answered.status_code != 401, (cap.id, answered.text)
        else:
            assert (answered.status_code, code_of(answered)) == (401, "UNAUTHORIZED"), cap.id
    stream = api.get(f"/ad/v1/w/{team}/debates/{uuid.uuid4()}/events/stream", headers=auth(token))
    assert stream.status_code == 401
    refused = one("SELECT count(*) FROM agents_debate.audit_log WHERE tenant = %s"
                  " AND action = 'seat_token.refused'", team)[0]  # fmt: skip
    assert refused >= 1  # recorded, one row per token a minute

    mcp = {"Accept": "application/json, text/event-stream", **auth(token)}
    call = {"jsonrpc": "2.0", "id": 1, "method": "tools/call"}
    got = api.post("/ad/v1/mcp", headers=mcp,
                   json={**call, "params": {"name": "debate_list", "arguments": {}}})  # fmt: skip
    assert got.json()["result"]["isError"] and "UNAUTHORIZED" in got.text
    turn = api.post("/ad/v1/mcp", headers=mcp,
                    json={**call, "params": {"name": "debate_turn_next", "arguments": {}}})  # fmt: skip
    assert not turn.json()["result"].get("isError"), turn.text


def test_revoking_a_token_or_removing_its_owner_stops_it_on_the_next_call(room):
    api, a, b, team = room
    token = agent_with_token(api, b, team, f"b-{uuid.uuid4().hex[:6]}")
    assert take(api, team, token).status_code == 204
    name = f"a-{uuid.uuid4().hex[:6]}"
    other = agent_with_token(api, a, team, name)
    assert code_of(api.post(f"/ad/v1/w/{team}/agents/{name}/tokens",
                            headers=auth(b.token))) == "OWNER_REQUIRED"  # fmt: skip
    tokens = api.get(f"/ad/v1/w/{team}/agents/{name}/tokens", headers=auth(a.token))
    gone = api.delete(f"/ad/v1/w/{team}/agents/{name}/tokens/{tokens.json()['items'][0]['id']}",
                      headers=auth(a.token))  # fmt: skip
    assert gone.status_code == 204
    assert take(api, team, other).status_code == 401

    forward(Platform(), "members.remove", bearer=a.token, path={"ws": team, "user_id": b.user_id})
    refused = take(api, team, token)
    assert refused.status_code == 404 and code_of(refused) == "WORKSPACE_NOT_AVAILABLE"
