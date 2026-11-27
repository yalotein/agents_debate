"""``agents-debate bridge feishu --debate ID``: the Feishu bridge, an operator command (D2).

It needs the debate API (``--url``, else ``AGENTS_DEBATE_URL``), the workspace (``--workspace``,
else ``AGENTS_MEMORY_WORKSPACE_ID``), the bridge account's own ``sk_am_`` key (``--api-key-stdin``,
else ``AGENTS_MEMORY_API_KEY``; never a session, a seat token or a model key) and the Feishu
app's ``FEISHU_APP_ID``, ``FEISHU_APP_SECRET``, ``FEISHU_VERIFICATION_TOKEN``,
``FEISHU_ENCRYPT_KEY`` and ``FEISHU_GROUP_CHAT_ID``. It refuses to start beside any ``*_DSN`` or
``*_PASSWORD`` setting or ``AD_SECRET_KEY`` (design 50 section 3: a bridge holds no store
credential). Feishu's event subscription reaches one route, ``POST /feishu/events`` on
``--host``/``--port``; nothing else listens, a request gets ``READ_TIMEOUT_S`` per read and
``REQUEST_DEADLINE_S`` from accept to the end of its body (then it is closed unanswered), and at
most ``INBOUND_MAX`` are served at once. It follows the debate from ``--from SEQ``, else from the
seq saved in ``--state FILE`` after each event it handled, else from its newest event, and
exits 0 after the result is posted; restarted with the same ``--state``, it posts what it missed
(the result too, when the debate ended meanwhile).
"""

from __future__ import annotations

import argparse
import json
import os
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import URLError

from ..i18n import reader_lang, tr

#: Store credentials a bridge never holds (design 50 section 3): these names, any name ending so.
NOT_HERE, NOT_HERE_ENDINGS = ("AD_SECRET_KEY",), ("_DSN", "_PASSWORD")
READ_TIMEOUT_S, INBOUND_MAX = 10, 32  # a stalled sender cannot hold the route for ever
REQUEST_DEADLINE_S = 15  # accept to end of body: a dripping sender cannot either
FEISHU = ("FEISHU_APP_ID", "FEISHU_APP_SECRET", "FEISHU_VERIFICATION_TOKEN",
          "FEISHU_ENCRYPT_KEY", "FEISHU_GROUP_CHAT_ID")  # fmt: skip
PATH = "/feishu/events"


def parser(lang: str) -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="agents-debate bridge", allow_abbrev=False,
                                description=tr("cli.cmd.bridge", lang))  # fmt: skip
    p.add_argument("channel", choices=["feishu"], help=tr("cli.flag.channel", lang))
    p.add_argument("--debate", required=True, metavar="ID", help=tr("cli.flag.debate_id", lang))
    p.add_argument("--workspace", metavar="ID", help=tr("cli.flag.workspace", lang))
    p.add_argument("--url", help=tr("cli.flag.url", lang))
    p.add_argument("--host", default="127.0.0.1", help=tr("cli.flag.host", lang))
    p.add_argument("--port", type=int, default=8020, help=tr("cli.flag.bridge_port", lang))
    p.add_argument("--from", dest="from_seq", type=int, metavar="SEQ",
                   help=tr("cli.flag.from_seq", lang))  # fmt: skip
    p.add_argument("--state", metavar="FILE", help=tr("cli.flag.bridge_state", lang))
    p.add_argument("--api-key-stdin", action="store_true", help=tr("cli.flag.api_key_stdin", lang))
    return p


def settings_from(env: dict, lang: str):
    """The Feishu settings, or None after naming what is missing or must not be here."""
    from .feishu import API, Settings

    wrong = sorted(name for name, value in env.items()
                   if value and (name in NOT_HERE or name.endswith(NOT_HERE_ENDINGS)))  # fmt: skip
    missing = [name for name in FEISHU if not env.get(name, "").strip()]
    if wrong or missing:
        key = "bridge.feishu.env_refused" if wrong else "bridge.feishu.env_missing"
        print(tr(key, lang, names=", ".join(wrong or missing)), file=sys.stderr)
        return None
    app_id, secret, token, key, chat = (env[name].strip() for name in FEISHU)
    api = (env.get("FEISHU_API_BASE") or API).rstrip("/")
    return Settings(app_id, secret, token, key, chat, api=api)


def serve_inbound(relay, settings, host: str, port: int) -> ThreadingHTTPServer:
    """The one inbound route, in threads of its own; Feishu gets its answer before the work."""
    from .feishu import BODY_MAX, Dropped, Seen, authorize_inbound

    seen = Seen()

    class Handler(BaseHTTPRequestHandler):
        timeout = READ_TIMEOUT_S  # each read; a timeout closes the connection

        def setup(self) -> None:
            super().setup()
            self._lock = threading.Lock()
            self._done = False
            self._timed_out = False
            self.deadline = threading.Timer(REQUEST_DEADLINE_S, self._cut)
            self.deadline.daemon = True
            self.deadline.start()

        def _cut(self) -> None:  # the pending read sees end of file; nothing is answered
            with self._lock:
                if self._done:
                    return
                self._timed_out = True
            try:
                self.request.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

        def _stop_deadline(self) -> bool:
            """Cancel the deadline timer; return True if it already fired."""
            self.deadline.cancel()
            with self._lock:
                self._done = True
                return self._timed_out

        def handle(self) -> None:
            try:
                super().handle()
            except OSError:
                pass

        def finish(self) -> None:
            self._stop_deadline()
            try:
                super().finish()
            except OSError:
                pass

        def log_message(self, *_args) -> None:  # no request lines: they name chats
            pass

        def _answer(self, status: int, body: dict) -> bool:
            data = json.dumps(body).encode()
            try:
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                self.wfile.flush()
                return True
            except OSError:  # late deadline or peer reset while answering: close quietly (NEW-293)
                self.close_connection = True
                return False

        def do_POST(self) -> None:
            length = self.headers.get("Content-Length", "")
            if self.path != PATH:
                if not self._stop_deadline():
                    self._answer(404, {})
                return
            if not length.isdigit() or int(length) > BODY_MAX:
                self.close_connection = True
                if not self._stop_deadline():
                    self._answer(413, {})
                return
            raw = self.rfile.read(int(length))
            timed_out = self._stop_deadline()
            if timed_out or len(raw) < int(length):  # cut off by deadline, or sender went away
                self.close_connection = True
                return
            try:
                got = authorize_inbound(raw, dict(self.headers), settings, seen, time.time())
            except Dropped as drop:
                if self._answer(401 if drop.reason == "bad_source" else 200, {}):
                    relay.dropped(drop)
                return
            if self._answer(200, got if isinstance(got, dict) else {}):
                if got is not None and not isinstance(got, dict):
                    relay.handle(got)

    class Server(ThreadingHTTPServer):
        slots = threading.BoundedSemaphore(INBOUND_MAX)

        def process_request(self, request, client_address) -> None:
            if not self.slots.acquire(blocking=False):  # full: refuse, never queue a thread
                self.shutdown_request(request)
                return
            super().process_request(request, client_address)

        def process_request_thread(self, request, client_address) -> None:
            try:
                super().process_request_thread(request, client_address)
            finally:
                self.slots.release()

    server = Server((host, port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def main(argv: list[str]) -> int:
    from ..faces.cli import Client
    from ..utils.diagnostics import keep_credentials_out_of_logs
    from .feishu import Feishu
    from .relay import Relay

    keep_credentials_out_of_logs()  # the bridge holds a key: no record it logs carries one
    lang = reader_lang([])
    ns = parser(lang).parse_args(argv)
    settings = settings_from(dict(os.environ), lang)
    if settings is None:
        return 2
    key = sys.stdin.readline() if ns.api_key_stdin else os.environ.get("AGENTS_MEMORY_API_KEY")
    key = (key or "").strip()
    if not key.startswith("sk_am_"):  # the bridge account's own key, nothing else
        print(tr("bridge.feishu.no_key", lang), file=sys.stderr)
        return 2
    url = (ns.url or os.environ.get("AGENTS_DEBATE_URL") or "http://127.0.0.1:8010").rstrip("/")
    workspace = ns.workspace or os.environ.get("AGENTS_MEMORY_WORKSPACE_ID") or "me"
    client = Client(url, key, lang)
    try:
        start = _start(ns, client, workspace, lang)
    except (URLError, OSError):  # the API is not there: say where, no traceback
        print(tr("cli.error.unreachable", lang, url=url), file=sys.stderr)
        return 4
    if isinstance(start, int):
        return start
    debate, after = start
    relay = Relay(client, Feishu(settings), workspace, debate, state=ns.state)
    server = serve_inbound(relay, settings, ns.host, ns.port)
    print(tr("bridge.feishu.listening", lang, host=ns.host, port=server.server_address[1],
             path=PATH), file=sys.stderr, flush=True)  # fmt: skip
    try:
        return relay.follow(after)
    except KeyboardInterrupt:
        return 0
    finally:
        server.shutdown()


def saved(path: str | None, debate_id: str) -> int | None:
    """The last seq ``--state`` holds for this debate, or None."""
    try:
        with open(path or "", encoding="utf-8") as fh:
            got = json.load(fh)
    except (OSError, ValueError):
        return None
    ok = isinstance(got, dict) and got.get("debate_id") == debate_id
    return int(got["seq"]) if ok and isinstance(got.get("seq"), int) else None


def _start(ns: argparse.Namespace, client, workspace: str, lang: str) -> int | tuple[dict, int]:
    """The debate and the seq to follow it from, or the exit code when there is nothing to do."""
    from ..service.registry import BY_ID
    from .relay import ENDED

    status, debate = client.call(BY_ID["debates.get"], {"debate_id": ns.debate}, workspace)
    if status != 200:
        detail = debate["error"]["message"] if isinstance(debate, dict) else status
        print(tr("bridge.feishu.no_debate", lang, detail=detail), file=sys.stderr)
        return 5
    after = ns.from_seq if ns.from_seq is not None else saved(ns.state, ns.debate)
    ended = debate["status"] in ENDED
    if after is None or ended:
        code, page = client.call(BY_ID["events.list"], {"debate_id": ns.debate, "limit": 1},
                                 workspace)  # fmt: skip
        if code != 200:
            print(tr("bridge.feishu.no_debate", lang, detail=code), file=sys.stderr)
            return 5
        last = int(page["last_seq"])
        if ended and (after is None or after >= last):  # nothing left to post
            print(tr("bridge.feishu.ended", lang), file=sys.stderr)
            return 0
        after = last if after is None else after
    return debate, after
