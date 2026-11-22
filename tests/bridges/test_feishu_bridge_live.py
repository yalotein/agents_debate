"""The Feishu bridge on real services against a local fake Feishu (rescue row 10.1; design 12
section 7, D2; RC-21, RC-22, RC-16 Feishu half, RC-20 replies, DIFC-07, EXCH-08).

The API serves on a loopback port, a real runner runs the debate with the fake debater CLI, and
the bridge runs in process with its own pinned ``sk_am_`` key (a member account). A workspace
owner binds two Feishu senders; only that bridge account may speak for them. The bridge
answers an unbound sender with the reason, refuses a non-host's /pause with the API's reason,
passes a member's message on as an intervention named for that person (once, though Feishu
delivers it twice), runs a host's /pause and /resume, posts each accepted speech, and posts the
result in pieces whose ids stay the same when a piece is sent again. Gate tier 2 only.
"""

import json
import os
import signal
import subprocess
import sys
import threading
from urllib.request import Request, urlopen

import httpx
import pytest

from agents_debate.bridges import feishu, serve_inbound
from agents_debate.bridges.relay import Relay
from agents_debate.faces.cli import Client
from agents_debate.identity import Platform
from agents_debate.service.registry import BY_ID
from agents_debate.web_session import forward
from tests.bridges.fake_feishu import (
    APP_ID,
    APP_SECRET,
    CHAT,
    ENCRYPT_KEY,
    TOKEN,
    FakeFeishu,
    event,
    text_of,
)
from tests.runner.support import fake_cli, first_in_queue, one, start_runner, wait_until
from tests.service.support import PASSWORD, join, new_team, person, serving
from tests.tier2 import requires_tier2

pytestmark = requires_tier2


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def push(inbound: str, raw: bytes, headers: dict) -> int:
    with urlopen(Request(inbound, raw, headers, method="POST"), timeout=30) as resp:
        return resp.status


@pytest.fixture
def fake(monkeypatch):
    monkeypatch.setattr(feishu, "BACKOFF_S", 0.0)
    monkeypatch.setattr(feishu, "PIECE_BYTES", 600)  # the result goes in several pieces
    server = FakeFeishu()
    yield server
    server.close()


def test_the_bridge_follows_a_debate_and_answers_the_group(fake, tmp_path):
    a, b, bridge = person(), person(), person()
    team = new_team(a)
    join(a, team, b)
    join(a, team, bridge)
    _, minted = forward(Platform(), "keys.create", bearer=bridge.token,
                        body={"label": "feishu bridge", "workspace_id": team,
                              "password": PASSWORD})  # fmt: skip
    key = minted["api_key"]
    assert key.startswith("sk_am_")
    with serving() as url:
        base = f"{url}/ad/v1/w/{team}"

        def bind(who, open_id: str, user, name: str) -> httpx.Response:
            return httpx.put(f"{base}/bridges/feishu/bindings/{open_id}", headers=auth(who.token),
                             json={"user_id": user.user_id, "bridge_user_id": bridge.user_id,
                                   "name": name}, timeout=30)  # fmt: skip

        refused = bind(b, "ou_bea", b, "Bea")  # a member cannot bind anyone
        assert refused.json()["error"]["code"] == "OWNER_REQUIRED"
        assert bind(a, "ou_ann", a, "Ann").status_code == 200
        assert bind(a, "ou_bea", b, "Bea").status_code == 200
        listed = httpx.get(f"{base}/bridges/feishu/bindings", headers=auth(a.token), timeout=30)
        assert [i["external_id"] for i in listed.json()["items"]] == ["ou_ann", "ou_bea"]

        seats = [{"name": "Ana", "stance": "support", "kind": "claude_code"},
                 {"name": "Ben", "stance": "oppose", "kind": "claude_code"}]  # fmt: skip
        made = httpx.post(f"{base}/debates", headers=auth(a.token), timeout=30,
                          json={"topic": "Should bridges be API clients?", "seats": seats,
                                "language": "en",
                                "config": {"rounds": 3, "web_search": False}})  # fmt: skip
        assert made.status_code == 201, made.text
        debate = made.json()
        # Only the bridge account the binding names may speak for a sender, not even its owner.
        forged = httpx.post(f"{base}/debates/{debate['id']}/interventions", timeout=30,
                            headers={**auth(a.token), "X-AD-Sender": "feishu:ou_bea"},
                            json={"text": "I am Bea"})  # fmt: skip
        assert forged.json()["error"]["code"] == "SENDER_NOT_BOUND"
        other = httpx.get(f"{base}/debates/{debate['id']}", timeout=30,
                          headers={**auth(key), "X-AD-Sender": "feishu:ou_bea"})  # fmt: skip
        assert other.json()["error"]["details"]["fields"][0]["field"] == "X-AD-Sender"

        client = Client(url, key, "en")
        relay = Relay(client, feishu.Feishu(fake.settings()), team, debate)
        inbound_server = serve_inbound(relay, fake.settings(), "127.0.0.1", 0)
        inbound = f"http://127.0.0.1:{inbound_server.server_address[1]}/feishu/events"
        _, page = client.call(BY_ID["events.list"], {"debate_id": debate["id"]}, team)
        ended: list[int] = []
        follower = threading.Thread(target=lambda: ended.append(relay.follow(page["last_seq"])),
                                    daemon=True)  # fmt: skip
        follower.start()
        try:
            restarted = serve_inbound(relay, fake.settings(), "127.0.0.1", 0)  # a new Seen
            again = f"http://127.0.0.1:{restarted.server_address[1]}/feishu/events"
            result_piece = run_the_room(fake, (inbound, again), base, a, debate["id"], tmp_path,
                                        bridge.user_id)  # fmt: skip
            restarted.shutdown()
            follower.join(120)
            assert ended == [0]  # the result went, then the bridge ended
        finally:
            inbound_server.shutdown()
    results = [m for m in fake.messages if text_of(m).startswith("Debate result (")]
    total = int(text_of(results[0]).split("/")[1].split(")")[0])
    assert total > 1 and len(results) == total  # every piece once, in order
    assert [m["uuid"] for m in results] == [
        feishu.piece_id(f"{debate['id']}:result", i) for i in range(total)]  # fmt: skip
    assert fake.attempts.count(result_piece) == 2  # sent again with the same id
    assert "Claim map" in "\n".join(text_of(m) for m in results)


def replayed(fake: FakeFeishu, url: str, sent: tuple[bytes, dict]) -> None:
    """``sent`` pushed again to a bridge that has never seen it (as after a restart), once
    its answer was tried again under the same uuid (so Feishu shows it once)."""
    pushed = feishu.decrypt(fake.settings().encrypt_key, json.loads(sent[0])["encrypt"])
    reply = feishu.piece_id(f"reply:{pushed['header']['event_id']}", 0)
    before = fake.attempts.count(reply)
    assert push(url, *sent) == 200
    wait_until(lambda: fake.attempts.count(reply) > before, 30, "the replayed request's answer")


def replies_to(fake: FakeFeishu, raw: bytes) -> list[str]:
    pushed = feishu.decrypt(fake.settings().encrypt_key, json.loads(raw)["encrypt"])
    wanted = pushed["event"]["message"]["message_id"]
    return [text_of(m) for m in fake.wait(lambda m: m["reply_to"] == wanted)]


def run_the_room(fake: FakeFeishu, urls: tuple[str, str], base: str, a, debate: str, tmp_path,
                 bridge_user_id: str) -> str:  # fmt: skip
    inbound, restarted = urls
    stranger = event("Let me in", "ou_stranger")
    assert push(inbound, *stranger) == 200
    (text,) = replies_to(fake, stranger[0])
    assert "not bound" in text and "ou_stranger" in text

    started = httpx.post(f"{base}/debates/{debate}/start", headers=auth(a.token), timeout=30)
    assert started.status_code == 200, started.text

    pause = event("/pause now", "ou_bea")  # Bea is a member, not the host
    push(inbound, *pause)
    (text,) = replies_to(fake, pause[0])
    assert text.endswith("Not done: Only the host of this debate can do this.")

    said = event("Who pays for the bridge?", "ou_bea", event_id="evt-bea-1")
    push(inbound, *said)
    push(inbound, *event("Who pays for the bridge?", "ou_bea", event_id="evt-bea-1"))  # again
    (text,) = replies_to(fake, said[0])
    assert "Passed on to the debate" in text
    replayed(fake, restarted, said)  # replayed after a restart: the API still makes one
    rows = one("SELECT count(*), min(display_name) FROM agents_debate.interventions"
               " WHERE debate_id = %s", debate)  # fmt: skip
    assert rows == (1, "Bea")
    payload = one("SELECT payload FROM agents_debate.events WHERE debate_id = %s"
                  " AND type = 'intervention.posted'", debate)[0]  # fmt: skip
    assert (payload["sender"], payload["via"], payload["bridge_user_id"]) == (
        "Bea", "feishu", bridge_user_id)  # fmt: skip

    sent = {}
    for command, word in (
        ("/pause", "Paused. The debate is now paused."),
        ("/resume", "Resumed. The debate is now waiting for a runner."),
    ):
        sent[command] = event(command, "ou_ann")  # Ann is the host
        push(inbound, *sent[command])
        (text,) = replies_to(fake, sent[command][0])
        assert text.endswith(word), text
    replayed(fake, restarted, sent["/pause"])  # a captured /pause after a restart does nothing
    assert one("SELECT status FROM agents_debate.debates WHERE id = %s", debate)[0] == "queued"
    paused = one("SELECT count(*), min(actor_id), min(payload::text)::jsonb FROM"
                 " agents_debate.events WHERE debate_id = %s AND type = 'control.paused'",
                 debate)  # fmt: skip
    assert paused[:2] == (1, a.user_id)
    assert (paused[2]["via"], paused[2]["bridge_user_id"]) == ("feishu", bridge_user_id)

    result_piece = feishu.piece_id(f"{debate}:result", 1)
    fake.fail[result_piece] = 1  # the second piece of the result fails once
    first_in_queue(debate)
    runner = start_runner(fake_cli(tmp_path, seconds=0.2), tmp_path / "runner.log")
    try:
        wait_until(lambda: one("SELECT status FROM agents_debate.debates WHERE id = %s",
                               debate)[0] == "completed", 120, "the debate to end")  # fmt: skip
        speeches = fake.wait(lambda m: text_of(m).startswith("Ana (support), round 1"))
        assert "A fake view" in text_of(speeches[0])
    finally:
        runner.send_signal(signal.SIGTERM)
        runner.wait(60)
    return result_piece


def test_the_operator_command_answers_the_group_and_exits_with_the_result(fake, tmp_path):
    """``agents-debate bridge feishu`` as an operator runs it: key on stdin, settings from the
    environment, the inbound port printed, a stopped debate's result posted, exit 0. Restarted
    with its ``--state`` behind, it posts what it missed, the result too; then nothing."""
    a, bridge = person(), person()
    team = new_team(a)
    join(a, team, bridge)
    _, minted = forward(Platform(), "keys.create", bearer=bridge.token,
                        body={"label": "bridge", "workspace_id": team,
                              "password": PASSWORD})  # fmt: skip
    with serving() as url:
        base = f"{url}/ad/v1/w/{team}"
        seats = [{"name": "Ana", "stance": "support", "kind": "claude_code"},
                 {"name": "Ben", "stance": "oppose", "kind": "claude_code"}]  # fmt: skip
        made = httpx.post(f"{base}/debates", headers=auth(a.token), timeout=30,
                          json={"topic": "桥接应该是 API 客户端吗？", "seats": seats,
                                "start": True})  # fmt: skip
        assert made.status_code == 201, made.text
        debate = made.json()["id"]
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("AD_", "AM_", "FEISHU_", "AGENTS_MEMORY_"))}  # fmt: skip
        env |= {"FEISHU_APP_ID": APP_ID, "FEISHU_APP_SECRET": APP_SECRET,
                "FEISHU_VERIFICATION_TOKEN": TOKEN, "FEISHU_ENCRYPT_KEY": ENCRYPT_KEY,
                "FEISHU_GROUP_CHAT_ID": CHAT, "FEISHU_API_BASE": fake.api,
                "AGENTS_DEBATE_URL": url, "AGENTS_MEMORY_WORKSPACE_ID": team}  # fmt: skip
        state = tmp_path / "bridge.json"
        command = [sys.executable, "-m", "agents_debate", "bridge", "feishu", "--debate", debate,
                   "--port", "0", "--api-key-stdin", "--state", str(state)]  # fmt: skip
        proc = subprocess.Popen(command, env=env, stdin=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True)  # fmt: skip
        try:
            proc.stdin.write(minted["api_key"] + "\n")
            proc.stdin.close()
            listening = proc.stderr.readline()
            inbound = listening.split("POST ", 1)[1].strip()
            stranger = event("你好", "ou_stranger")
            assert push(inbound, *stranger) == 200
            (text,) = replies_to(fake, stranger[0])
            assert "ou_stranger" in text and "没有绑定" in text  # the debate's language: zh
            stop = httpx.post(f"{base}/debates/{debate}/stop", json={}, headers=auth(a.token),
                              timeout=30)  # fmt: skip
            assert stop.status_code == 200, stop.text
            assert proc.wait(60) == 0, proc.stderr.read()
        finally:
            proc.kill()
        last = json.loads(state.read_text())
        assert last["debate_id"] == debate and last["seq"] > 1
        result_id = feishu.piece_id(f"{debate}:result", 0)
        sent = fake.attempts.count(result_id)

        def restart() -> subprocess.CompletedProcess:
            return subprocess.run(command, env=env, input=minted["api_key"] + "\n", text=True,
                                  capture_output=True, timeout=60)  # fmt: skip

        state.write_text(json.dumps({"debate_id": debate, "seq": 1}))  # down since seq 1
        assert restart().returncode == 0
        assert fake.attempts.count(result_id) == sent + 1  # posted again, under the same uuid
        assert json.loads(state.read_text()) == last
        done = restart()  # it saw the end: nothing left to post
        assert done.returncode == 0 and fake.attempts.count(result_id) == sent + 1, done.stderr
    (result,) = [m for m in fake.messages if text_of(m).startswith("辩论结果")]
    assert result["uuid"] == feishu.piece_id(f"{debate}:result", 0)
