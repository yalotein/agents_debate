"""The Feishu bridge without services (rescue row 10.1; design 12 section 7, EXCH-08).

The one inbound gate, one case per reason; posts that carry no markup; long texts in pieces
whose ids stay the same on a retry, so a fake Feishu that fails a piece once still shows each
piece once; the inbound route's body cap; the operator command's refusals.
"""

import json
import os
import select
import socket
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

from agents_debate import bridges
from agents_debate.bridges import feishu, serve_inbound
from agents_debate.bridges import relay as relay_module
from agents_debate.bridges.relay import Relay
from agents_debate.bridges.feishu import Dropped, Feishu, Inbound, Seen, authorize_inbound
from agents_debate.faces.cli import Client
from tests.bridges.fake_feishu import CHAT, FakeFeishu, encrypt, event, text_of

SETTINGS = feishu.Settings("cli_test_app", "throwaway", "throwaway-verification-token",
                           "throwaway-encrypt-key", CHAT)  # fmt: skip


def gate(raw, headers, seen=None, now=None):
    return authorize_inbound(raw, headers, SETTINGS, seen or Seen(), now or time.time())


def reason(raw, headers, **kw) -> str:
    with pytest.raises(Dropped) as caught:
        gate(raw, headers, **kw)
    return caught.value.reason


def test_an_allowed_message_names_its_sender_without_mention_placeholders():
    raw, headers = event("@_user_1  Who pays?", "ou_bea",
                         mentions=[{"key": "@_user_1", "name": "Debate bot"}])  # fmt: skip
    got = gate(raw, headers)
    assert isinstance(got, Inbound)
    assert (got.text, got.sender_id, got.chat_id, got.sender_kind) == (
        "Who pays?", "ou_bea", CHAT, "user")  # fmt: skip


def test_every_reason_a_message_is_dropped():
    assert reason(*event("hi", token="wrong")) == "bad_source"
    raw, headers = event("hi")
    assert isinstance(gate(raw, {k.lower(): v for k, v in headers.items()}), Inbound)
    assert reason(raw, {**headers, "X-Lark-Signature": "0" * 64}) == "bad_source"
    assert reason(raw[:-2] + b" }", headers) == "bad_source"  # the body was changed
    assert reason(json.dumps({"event": {}}).encode(), headers) == "bad_source"  # not encrypted
    assert reason(*event("hi", sign_key="another-key")) == "bad_source"
    old = time.time() - 301
    assert reason(*event("hi", stamp=old)) == "stale"  # a captured request replayed later
    with pytest.raises(Dropped) as late:
        gate(*event("hi", sent_at=old))  # Feishu delivering an old message: it is answered
    assert late.value.reason == "stale" and late.value.message is not None
    seen = Seen()
    raw, headers = event("hi", event_id="evt-1")
    assert isinstance(gate(raw, headers, seen=seen), Inbound)
    assert reason(*event("hi", event_id="evt-1"), seen=seen) == "replay"
    assert reason(*event("hi", chat="oc_other")) == "wrong_chat"
    # A late message from another chat or a bot, or a late one again, is never answered.
    assert reason(*event("hi", chat="oc_other", sent_at=old)) == "wrong_chat"
    assert reason(*event("hi", kind="app", sent_at=old)) == "not_human"
    raw, headers = event("hi", event_id="evt-late", sent_at=old)
    assert reason(raw, headers, seen=seen) == "stale"
    assert reason(raw, headers, seen=seen) == "replay"
    assert reason(*event("hi", kind="app")) == "not_human"
    assert reason(*event("", message_type="image")) == "not_text"
    assert reason(*event("x" * 2001)) == "too_large"
    assert reason(b" " * (feishu.BODY_MAX + 1), {}) == "too_large"
    assert feishu.SILENT == {"bad_source", "replay", "wrong_chat", "not_human"}


def test_the_url_check_is_answered_only_with_the_right_token():
    good = json.dumps({"encrypt": encrypt({"type": "url_verification", "challenge": "c1",
                                           "token": SETTINGS.token})}).encode()  # fmt: skip
    assert gate(good, {}) == {"challenge": "c1"}
    bad = json.dumps({"encrypt": encrypt({"type": "url_verification", "challenge": "c1",
                                          "token": "nope"})}).encode()  # fmt: skip
    assert reason(bad, {}) == "bad_source"


def test_a_post_holds_plain_text_only_and_no_mention_or_control_character():
    text = 'Hi <at user_id="all"></at> \x1b[31mred‮\n[link](http://x) **b**'
    content = json.loads(feishu.post("T", feishu.safe(text), "zh"))
    body = content["zh_cn"]
    assert {e["tag"] for line in body["content"] for e in line} == {"text"}
    joined = "\n".join(e["text"] for line in body["content"] for e in line)
    assert "<at" not in joined and "\x1b" not in joined and "‮" not in joined
    assert "[link](http://x) **b**" in joined  # shown as typed, never rendered


def test_pieces_keep_the_text_and_fit_the_limit():
    text = "\n".join(f"第{i}行 " + "词" * (i * 37 % 400) for i in range(200))
    parts = feishu.pieces(text, 1000)
    assert len(parts) > 5 and all(len(p.encode()) <= 1000 for p in parts)
    assert "".join(parts).replace("\n", "") == text.replace("\n", "")
    room = 1000 - feishu.LINE_BYTES
    assert feishu.pieces("a" * 2500, 1000) == ["a" * room, "a" * room, "a" * (2500 - 2 * room)]
    assert feishu.piece_id("d:7", 0) == feishu.piece_id("d:7", 0) != feishu.piece_id("d:7", 1)
    assert len(feishu.piece_id("d:7", "incomplete")) <= 50


@pytest.mark.parametrize("text", [
    "\n".join(["x"] * 20000),  # many short lines: each costs its element
    '"' * 65536,  # escaped twice: four bytes a char
    '\\\t"\n' * 16000,
    "😀" * 20000 + "\n" + "词\n" * 5000,
], ids=["short_lines", "quotes", "escapes", "wide"])  # fmt: skip
def test_every_piece_as_sent_stays_under_feishus_30_kb(text):
    parts = feishu.pieces(feishu.safe(text))
    for i, part in enumerate(parts):
        body = {
            "msg_type": "post",
            "receive_id": "oc_" + "c" * 60,
            "uuid": feishu.piece_id("k", i),
            "content": feishu.post('"' * 200 + f" ({i + 1}/{len(parts)})", part, "zh"),
        }
        assert len(json.dumps(body, ensure_ascii=False).encode()) < 30_000
    assert "".join(parts).replace("\n", "") == feishu.safe(text).replace("\n", "")


@pytest.fixture
def fake(monkeypatch):
    monkeypatch.setattr(feishu, "BACKOFF_S", 0.0)
    server = FakeFeishu()
    yield server
    server.close()


def test_a_long_text_goes_in_pieces_once_each_through_a_failure_and_a_restart(fake, monkeypatch):
    monkeypatch.setattr(feishu, "PIECE_BYTES", 300)
    text = "\n".join(f"Line {i}: " + "word " * 20 for i in range(12))
    second = feishu.piece_id("deb:result", 1)
    fake.fail[second] = 1  # the second piece fails once and is sent again
    assert Feishu(fake.settings()).send("deb:result", "Result", text, "en", "rest missing")
    n = len(fake.messages)
    assert n > 3 and fake.attempts.count(second) == 2
    assert [m["uuid"] for m in fake.messages] == [
        feishu.piece_id("deb:result", i) for i in range(n)
    ]
    assert text_of(fake.messages[0]).startswith(f"Result (1/{n})")
    # A restart posts the same item again: the same ids, so the group sees nothing new.
    assert Feishu(fake.settings()).send("deb:result", "Result", text, "en", "rest missing")
    assert len(fake.messages) == n


def test_a_piece_that_keeps_failing_is_followed_by_the_incomplete_note(fake, monkeypatch):
    monkeypatch.setattr(feishu, "PIECE_BYTES", 300)
    text = "\n".join("word " * 40 for _ in range(4))
    fake.fail[feishu.piece_id("deb:9", 1)] = feishu.RETRIES
    assert not Feishu(fake.settings()).send("deb:9", "Ana", text, "en", "The rest is missing.")
    assert [m["uuid"] for m in fake.messages] == [
        feishu.piece_id("deb:9", 0), feishu.piece_id("deb:9", "incomplete")]  # fmt: skip
    assert text_of(fake.messages[-1]).endswith("The rest is missing.")


def test_an_api_that_cannot_answer_is_no_claim_that_there_is_no_result(fake):
    """Status 0 (or a 5xx) is not ``RESULT_NOT_READY``: ``follow`` must come back for it."""
    gone = Client("http://127.0.0.1:9", "sk_am_throwaway", "en")
    relay = Relay(gone, Feishu(fake.settings()), "team", {"id": "d1", "seats": []})
    with pytest.raises(OSError):
        relay.post_result("completed")
    assert fake.attempts == []


class Recorder:
    """Stands in for the relay: what the route passed on, and the reasons it dropped."""

    def __init__(self) -> None:
        self.handled: list = []
        self.reasons: list = []

    def handle(self, message) -> None:
        self.handled.append(message)

    def dropped(self, drop) -> None:
        self.reasons.append(drop.reason)


def post_to(url: str, raw: bytes, headers: dict) -> tuple[int, dict]:
    try:
        with urlopen(Request(url, raw, headers, method="POST"), timeout=10) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except HTTPError as exc:
        return exc.code, {}


def test_the_inbound_route_answers_feishu_first_and_refuses_the_rest():
    relay = Recorder()
    server = serve_inbound(relay, SETTINGS, "127.0.0.1", 0)
    url = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        raw, headers = event("Who pays?", "ou_bea")
        assert post_to(url + "/feishu/events", raw, headers) == (200, {})
        assert post_to(url + "/other", raw, headers)[0] == 404
        assert post_to(url + "/feishu/events", b"x" * (feishu.BODY_MAX + 1), {})[0] == 413
        assert post_to(url + "/feishu/events", *event("hi", token="bad"))[0] == 401
        assert post_to(url + "/feishu/events", *event("hi", chat="oc_x")) == (200, {})
        deadline = time.monotonic() + 5
        while len(relay.handled) + len(relay.reasons) < 3 and time.monotonic() < deadline:
            time.sleep(0.05)
        assert [m.text for m in relay.handled] == ["Who pays?"]
        assert relay.reasons == ["bad_source", "wrong_chat"]
    finally:
        server.shutdown()


def run_bridge(env: dict, stdin: str = "", before: tuple = ()) -> subprocess.CompletedProcess:
    base = {k: v for k, v in os.environ.items()
            if not k.startswith(("FEISHU_", "AD_", "AGENTS_MEMORY_"))}  # fmt: skip
    return subprocess.run(
        [sys.executable, "-m", "agents_debate", *before, "bridge", "feishu", "--debate", "d1"],
        env={**base, **env}, input=stdin, capture_output=True, text=True, timeout=60,
    )  # fmt: skip


FEISHU_ENV = {"FEISHU_APP_ID": "cli_x", "FEISHU_APP_SECRET": "s", "FEISHU_VERIFICATION_TOKEN": "t",
              "FEISHU_ENCRYPT_KEY": "k", "FEISHU_GROUP_CHAT_ID": CHAT}  # fmt: skip


def test_the_operator_command_refuses_missing_settings_a_store_credential_and_a_wrong_key():
    missing = run_bridge({"FEISHU_APP_ID": "cli_x"})
    assert missing.returncode == 2 and "FEISHU_APP_SECRET" in missing.stderr
    store = run_bridge({**FEISHU_ENV, "AD_DSN": "postgresql://x@127.0.0.1/qa"})
    assert store.returncode == 2 and "AD_DSN" in store.stderr
    for name in ("AD_APP_PASSWORD", "AGENTS_MEMORY_DSN", "AD_SECRET_KEY"):  # any store credential
        refused = run_bridge({**FEISHU_ENV, name: "throwaway"})
        assert refused.returncode == 2 and name in refused.stderr
    seat = run_bridge({**FEISHU_ENV, "AGENTS_MEMORY_API_KEY": "sk_ad_seat_x"})
    assert seat.returncode == 2 and "sk_am_" in seat.stderr
    zh = run_bridge({**FEISHU_ENV, "AGENTS_DEBATE_LANG": "zh"})
    assert zh.returncode == 2 and "访问密钥" in zh.stderr


def test_the_operator_command_takes_the_global_url_and_names_an_api_that_is_not_there():
    gone = run_bridge({**FEISHU_ENV, "AGENTS_MEMORY_API_KEY": "sk_am_throwaway"},
                      before=("--url", "http://127.0.0.1:9", "--workspace", "TEAM"))  # fmt: skip
    assert gone.returncode == 4 and "http://127.0.0.1:9" in gone.stderr
    assert "Traceback" not in gone.stderr


def test_a_stalled_request_is_cut_off_and_a_full_route_refuses_more(monkeypatch):
    monkeypatch.setattr(bridges, "READ_TIMEOUT_S", 0.5)
    monkeypatch.setattr(bridges, "INBOUND_MAX", 1)
    server = serve_inbound(Recorder(), SETTINGS, "127.0.0.1", 0)
    try:
        stalled = socket.create_connection(server.server_address, timeout=10)
        stalled.sendall(b"POST /feishu/events HTTP/1.1\r\nHost: x\r\nContent-Length: 65536"
                        b"\r\n\r\n{")  # fmt: skip
        time.sleep(0.2)  # the one slot is held
        with socket.create_connection(server.server_address, timeout=10) as second:
            assert second.recv(1) == b""  # refused at once, no thread for it
        started = time.monotonic()
        assert stalled.recv(1) == b""  # closed by the read timeout, not held for ever
        assert time.monotonic() - started < 5
        stalled.close()
        raw, headers = event("Who pays?", "ou_bea")
        assert post_to(f"http://127.0.0.1:{server.server_address[1]}/feishu/events", raw,
                       headers)[0] == 200  # the slot came back  # fmt: skip
    finally:
        server.shutdown()


def test_a_dripping_sender_is_cut_off_at_the_request_deadline_with_no_answer(monkeypatch):
    """One byte every 0.2 s never trips the 0.5 s read timeout; the total deadline does."""
    monkeypatch.setattr(bridges, "READ_TIMEOUT_S", 0.5)
    monkeypatch.setattr(bridges, "REQUEST_DEADLINE_S", 1.5)
    server = serve_inbound(Recorder(), SETTINGS, "127.0.0.1", 0)
    try:
        with socket.create_connection(server.server_address, timeout=10) as drip:
            drip.sendall(b"POST /feishu/events HTTP/1.1\r\nHost: x\r\nContent-Length: 100\r\n\r\n")
            started, got = time.monotonic(), None
            while time.monotonic() - started < 6:
                try:
                    drip.sendall(b"x")
                except OSError:
                    got = b""  # reset by the server: closed
                    break
                ready, _, _ = select.select([drip], [], [], 0.2)
                if ready:
                    try:
                        got = drip.recv(1024)
                    except OSError:
                        got = b""
                    break
            assert got == b""  # closed, with no answer
            assert time.monotonic() - started < 4
    finally:
        server.shutdown()


def test_seen_forgets_ids_after_the_window():
    seen = Seen()
    assert seen.first("e", 0.0) and not seen.first("e", 10.0)
    assert seen.first("e", 10.0 + 2 * feishu.FRESH_S + 1)


class FakeDebateApi(BaseHTTPRequestHandler):
    """The event stream ends the debate at seq 3, after Last-Event-ID; the result exists."""

    def log_message(self, *_args) -> None:
        pass

    def do_GET(self) -> None:
        if self.path.endswith("/events/stream"):
            after = int(self.headers.get("Last-Event-ID") or 0)
            frame = {"seq": 3, "type": "debate.completed", "payload": {"status": "completed"}}
            body = f"data: {json.dumps(frame)}\n\n".encode() if after < 3 else b""
            kind = "text/event-stream"
        else:
            body, kind = json.dumps({"markdown": "# Result"}).encode(), "application/json"
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def test_an_unwritable_state_file_is_reported_once_and_the_bridge_still_exits(
    fake, monkeypatch, tmp_path, caplog
):
    monkeypatch.setattr(relay_module, "RETRY_S", 0.05)
    api = ThreadingHTTPServer(("127.0.0.1", 0), FakeDebateApi)
    threading.Thread(target=api.serve_forever, daemon=True).start()
    client = Client(f"http://127.0.0.1:{api.server_address[1]}", "sk_am_throwaway", "en")
    state = str(tmp_path / "missing" / "state.json")  # its directory does not exist
    relay = Relay(client, Feishu(fake.settings()), "team", {"id": "d1", "seats": []}, state=state)
    got: list = []
    runner = threading.Thread(target=lambda: got.append(relay.follow(0)), daemon=True)
    try:
        runner.start()
        runner.join(10)
        assert got == [0]  # exited after the result, not reconnecting for ever
        lines = [r.getMessage() for r in caplog.records if "--state" in r.getMessage()]
        assert len(lines) == 1 and str(tmp_path) not in lines[0]
        assert [text_of(m).startswith("Debate result") for m in fake.messages] == [True]
    finally:
        api.shutdown()


def test_late_request_deadline_as_last_byte_arrives_closes_quietly(monkeypatch, capsys):
    """NEW-293: if the 15 s deadline fires right as the last body byte lands (or during write),
    the handler closes quietly with no BrokenPipeError/OSError traceback on stderr."""
    real_timer = bridges.threading.Timer
    fired = threading.Event()

    class RacingTimer:
        """Fires _cut() the exact moment cancel() is called after rfile.read finishes."""

        def __init__(self, _interval, func):
            self._func = func
            self.daemon = True
            self._ran = False

        def start(self) -> None:
            pass

        def cancel(self) -> None:
            if not self._ran:
                self._ran = True
                self._func()  # races right as the last byte lands and cancels the socket
                fired.set()

    monkeypatch.setattr(bridges.threading, "Timer", RacingTimer)
    relay = Recorder()
    server = serve_inbound(relay, SETTINGS, "127.0.0.1", 0)
    try:
        raw, headers = event("Last byte race?", "ou_bea")
        req = (
            b"POST /feishu/events HTTP/1.1\r\nHost: x\r\n"
            + "".join(f"{k}: {v}\r\n" for k, v in headers.items()).encode()
            + f"Content-Length: {len(raw)}\r\n\r\n".encode()
            + raw
        )
        with socket.create_connection(server.server_address, timeout=5) as sock:
            sock.sendall(req)
            assert fired.wait(5)
            try:
                got = sock.recv(1024)
            except OSError:
                got = b""
            assert got == b""  # closed unanswered
        time.sleep(0.1)  # let the handler thread finish its teardown
    finally:
        monkeypatch.setattr(bridges.threading, "Timer", real_timer)
        server.shutdown()

    captured = capsys.readouterr()
    assert "Traceback" not in captured.err and captured.err == ""
    assert relay.handled == []


def test_broken_socket_during_answer_write_closes_quietly(monkeypatch, capsys):
    """NEW-293, as a smoke test with a real peer that disappears: no traceback on stderr. On
    loopback the writes can finish before the reset lands, so the case that must fail without the
    fix is the next test, where the body write fails on purpose."""
    real_auth = feishu.authorize_inbound
    client_sock: list[socket.socket] = []

    def auth_while_peer_drops(*args, **kwargs):
        if client_sock:
            client_sock[0].close()  # peer disappears before _answer writes the response
            time.sleep(0.05)
        return real_auth(*args, **kwargs)

    monkeypatch.setattr(feishu, "authorize_inbound", auth_while_peer_drops)
    relay = Recorder()
    server = serve_inbound(relay, SETTINGS, "127.0.0.1", 0)
    try:
        raw, headers = event("Peer drops?", "ou_bea")
        req = (
            b"POST /feishu/events HTTP/1.1\r\nHost: x\r\n"
            + "".join(f"{k}: {v}\r\n" for k, v in headers.items()).encode()
            + f"Content-Length: {len(raw)}\r\n\r\n".encode()
            + raw
        )
        sock = socket.create_connection(server.server_address, timeout=5)
        client_sock.append(sock)
        sock.sendall(req)
        time.sleep(0.2)
    finally:
        server.shutdown()

    captured = capsys.readouterr()
    assert "Traceback" not in captured.err and captured.err == ""


def test_a_body_write_that_fails_closes_quietly_and_handles_nothing(capsys):
    """NEW-293, without a race: the peer reset the connection, so the body write raises
    BrokenPipeError inside _answer. The handler closes the connection with no traceback on
    stderr and passes nothing to the relay, since its answer did not go out. At the base commit
    the error escapes the handler and socketserver prints it."""
    made: list[BaseHTTPRequestHandler] = []
    relay = Recorder()
    server = serve_inbound(relay, SETTINGS, "127.0.0.1", 0)
    real_setup = server.RequestHandlerClass.setup

    def setup(handler: BaseHTTPRequestHandler) -> None:
        real_setup(handler)
        made.append(handler)
        write = handler.wfile.write

        def write_to_a_lost_peer(data):
            if data.startswith(b"{"):  # the body: the headers before it went out
                raise BrokenPipeError(32, "Broken pipe")
            return write(data)

        handler.wfile.write = write_to_a_lost_peer

    server.RequestHandlerClass.setup = setup
    try:
        raw, headers = event("Peer reset?", "ou_bea")
        req = (
            b"POST /feishu/events HTTP/1.1\r\nHost: x\r\n"
            + "".join(f"{k}: {v}\r\n" for k, v in headers.items()).encode()
            + f"Content-Length: {len(raw)}\r\n\r\n".encode()
            + raw
        )
        with socket.create_connection(server.server_address, timeout=5) as sock:
            sock.sendall(req)
            got = b""
            while chunk := sock.recv(1024):
                got += chunk  # until the server closes the connection
        assert got.startswith(b"HTTP/1.0 200") and b"{" not in got  # headers out, no body
    finally:
        server.RequestHandlerClass.setup = real_setup
        server.shutdown()

    captured = capsys.readouterr()
    assert captured.err == "" and "Traceback" not in captured.err
    assert len(made) == 1
    assert relay.handled == []  # the answer did not go out, so the message is not passed on
