"""``agents-debate bridge feishu --debate ID``: the Feishu bridge, an operator command (D2).

It needs the debate API (``--url``, else ``AGENTS_DEBATE_URL``), the workspace (``--workspace``,
else ``AGENTS_MEMORY_WORKSPACE_ID``), the bridge account's own ``sk_am_`` key (``--api-key-stdin``,
else ``AGENTS_MEMORY_API_KEY``; never a session, a seat token or a model key) and the Feishu
app's ``FEISHU_APP_ID``, ``FEISHU_APP_SECRET``, ``FEISHU_VERIFICATION_TOKEN``,
``FEISHU_ENCRYPT_KEY`` and ``FEISHU_GROUP_CHAT_ID``. It refuses to start beside a database DSN
or ``AD_SECRET_KEY`` (design 50 section 3: a bridge holds no store credential). Feishu's event
subscription reaches one route, ``POST /feishu/events`` on ``--host``/``--port``; nothing else
listens. It follows the debate from ``--from SEQ`` (default: its newest event) and exits 0
after the result is posted.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from ..i18n import reader_lang, tr

#: Store credentials a bridge never holds (design 50 section 3).
NOT_HERE = ("AD_DSN", "AD_RUNNER_DSN", "AD_MIGRATE_DSN", "AD_SECRET_KEY", "AM_PG_OWNER_DSN")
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
    p.add_argument("--api-key-stdin", action="store_true", help=tr("cli.flag.api_key_stdin", lang))
    return p


def settings_from(env: dict, lang: str):
    """The Feishu settings, or None after naming what is missing or must not be here."""
    from .feishu import API, Settings

    wrong = [name for name in NOT_HERE if env.get(name)]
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
        def log_message(self, *_args) -> None:  # no request lines: they name chats
            pass

        def _answer(self, status: int, body: dict) -> None:
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            self.wfile.flush()

        def do_POST(self) -> None:
            length = self.headers.get("Content-Length", "")
            if self.path != PATH:
                return self._answer(404, {})
            if not length.isdigit() or int(length) > BODY_MAX:
                self.close_connection = True
                return self._answer(413, {})
            raw = self.rfile.read(int(length))
            try:
                got = authorize_inbound(raw, dict(self.headers), settings, seen, time.time())
            except Dropped as drop:
                self._answer(401 if drop.reason == "bad_source" else 200, {})
                relay.dropped(drop)
                return
            self._answer(200, got if isinstance(got, dict) else {})
            if got is not None and not isinstance(got, dict):
                relay.handle(got)

    server = ThreadingHTTPServer((host, port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def main(argv: list[str]) -> int:
    from ..faces.cli import Client
    from ..service.registry import BY_ID
    from .feishu import Feishu
    from .relay import ENDED, Relay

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
    status, debate = client.call(BY_ID["debates.get"], {"debate_id": ns.debate}, workspace)
    if status != 200:
        detail = debate["error"]["message"] if isinstance(debate, dict) else status
        print(tr("bridge.feishu.no_debate", lang, detail=detail), file=sys.stderr)
        return 5
    after = ns.from_seq
    if after is None:
        if debate["status"] in ENDED:
            print(tr("bridge.feishu.ended", lang), file=sys.stderr)
            return 0
        code, page = client.call(BY_ID["events.list"], {"debate_id": ns.debate, "limit": 1},
                                 workspace)  # fmt: skip
        if code != 200:
            print(tr("bridge.feishu.no_debate", lang, detail=code), file=sys.stderr)
            return 5
        after = int(page["last_seq"])
    relay = Relay(client, Feishu(settings), workspace, debate)
    server = serve_inbound(relay, settings, ns.host, ns.port)
    print(tr("bridge.feishu.listening", lang, host=ns.host, port=server.server_address[1],
             path=PATH), file=sys.stderr, flush=True)  # fmt: skip
    try:
        return relay.follow(after)
    except KeyboardInterrupt:
        return 0
    finally:
        server.shutdown()
