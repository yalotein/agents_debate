"""The CLI face: one argparse tree built from ``CAPS`` (design 20 section 5).

``agents-debate`` is a client of the HTTP API: each capability leaf sends one request to
``--url`` and prints the answer, the body itself with ``--json``. Abbreviations are off on every
parser; an unknown word, or no command, exits 2. A password is never a flag: ``auth login`` and
``keys create`` read it from the terminal, or from stdin when no terminal is there (ruling F1).
``auth login`` saves the session, never a key, in ``~/.config/agents_debate/credentials.json``
(mode 0600), bound to the API address it signed in at. The reader language (``--lang``, then
``AGENTS_DEBATE_LANG``, then ``LANG``) is read before the parser is built, so help and usage
errors use it; ``--json`` asks the server for English so scripts see stable text.

Operator commands are not capabilities: ``serve``, ``runner``, ``provision``, ``migrate``,
``bridge feishu``, ``mcp serve`` and ``import-archive``. ``run``, ``seat`` and ``debates watch``
are compositions (``compose.py``). The ``turns`` leaves use ``AGENTS_DEBATE_SEAT_TOKEN`` when it
is set, never a member's key beside it.
Nothing here imports a web framework or a database driver at module level.
"""

from __future__ import annotations

import argparse
import getpass
import json
import os
import re
import signal
import subprocess
import sys
import unicodedata
from datetime import UTC, datetime
from importlib import import_module
from pathlib import Path
from typing import Any, NoReturn
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from .. import __version__
from ..errors import ApiError, error_body, exit_code
from ..i18n import catalogue, reader_lang, tr
from ..service.registry import CAPS, Cap
from .term import _clean, _lines

DEFAULT_URL = "http://127.0.0.1:8010"
POSITIONAL = {
    "topic": "TOPIC", "debate_id": "ID", "name": "NAME", "user": "USER", "user_id": "USER",
    "invite_id": "INVITE", "key_id": "KEY", "text": "TEXT", "agent_id": "NAME", "turn_id": "TURN",
    "token_id": "TOKEN", "seat_id": "SEAT",
}  # fmt: skip
GLOBAL_VALUES = ("--lang", "--url", "--workspace")  # the global flags that take a value
OPERATOR = ("provision", "migrate", "runner", "bridge")  # parse their own words; main() runs
SESSION_FIELDS = ("user_id", "email", "expires_at")  # what sign-in prints; the token stays saved
TIMEOUT = 60


class Parser(argparse.ArgumentParser):
    """argparse's own words stay English; AD adds one translated line and a hint, then exit 2."""

    lang = "en"

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        kwargs["allow_abbrev"] = False
        super().__init__(*args, **kwargs)

    def error(self, message: str) -> NoReturn:
        self.print_usage(sys.stderr)
        print(tr("cli.usage.error", self.lang, detail=message), file=sys.stderr)
        print(tr("cli.usage.hint", self.lang), file=sys.stderr)
        sys.exit(2)


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None  # a redirect never carries the bearer anywhere


OPENER = build_opener(ProxyHandler({}), _NoRedirect())  # no proxy from the environment


class Client:
    """One HTTP call per capability, with the caller's bearer and reader language."""

    def __init__(self, url: str, token: str | None, lang: str) -> None:
        self.url, self.token, self.lang = url.rstrip("/"), token, lang

    def call(
        self, cap: Cap, fields: dict[str, Any], workspace: str | None, extra: dict | None = None
    ) -> tuple[int, Any]:
        method, path = cap.http  # type: ignore[misc]
        values = dict(fields)
        path = path.replace("{ws}", quote(workspace or "me", safe=""))
        for name in re.findall(r"{(\w+)}", path):
            path = path.replace(f"{{{name}}}", quote(str(values.pop(name)), safe=""))
        url, data = self.url + path, None
        if method in ("GET", "DELETE"):
            query = {k: str(v).lower() if isinstance(v, bool) else v for k, v in values.items()}
            url += f"?{urlencode(query)}" if query else ""
        else:
            data = json.dumps(values).encode()
        headers = {"Accept": "application/json", "X-AD-Lang": self.lang, **(extra or {})}
        if data is not None:
            headers["Content-Type"] = "application/json"
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        try:
            with OPENER.open(Request(url, data, headers, method=method), timeout=TIMEOUT) as resp:
                return resp.status, _json(resp.read())
        except HTTPError as exc:
            body = _json(exc.read())
            if not (isinstance(body, dict) and isinstance(body.get("error"), dict)):
                body = error_body("INTERNAL_ERROR", self.lang, {"status": exc.code})
            return exc.code, body


def _json(raw: bytes) -> Any:
    try:
        return json.loads(raw) if raw else None
    except ValueError:
        return None


def build_parser(lang: str = "en") -> Parser:
    """The one tree: global flags, a leaf per capability, the operator commands."""
    Parser.lang = lang

    def t(key: str) -> str:
        return tr(key, lang)

    root = Parser(prog="agents-debate", description=t("cli.tree.description"))
    root.add_argument("--json", action="store_true", help=t("cli.flag.json"))
    root.add_argument("--lang", choices=["en", "zh"], help=t("cli.flag.lang"))
    root.add_argument("--url", help=t("cli.flag.url"))
    root.add_argument("--workspace", metavar="ID", help=t("cli.flag.workspace"))
    root.add_argument("--api-key-stdin", action="store_true", help=t("cli.flag.api_key_stdin"))
    root.add_argument("--version", action="version", version=__version__)
    root.set_defaults(help_of=root)
    groups: dict[tuple[str, ...], Any] = {(): root.add_subparsers(metavar="COMMAND")}

    def parent(words: tuple[str, ...]) -> Any:
        if words not in groups:
            group = parent(words[:-1]).add_parser(
                words[-1], help=t(f"cli.group.{words[-1]}"), description=t(f"cli.group.{words[-1]}")
            )
            group.set_defaults(help_of=group)
            groups[words] = group.add_subparsers(metavar="COMMAND")
        return groups[words]

    for cap in CAPS:
        if cap.cli:
            *path, name = cap.cli.split()
            summary = t(f"cap.{cap.id}.summary")
            leaf = parent(tuple(path)).add_parser(name, help=summary, description=summary)
            _leaf_arguments(leaf, cap, t)
            leaf.set_defaults(cap=cap)

    serve = parent(()).add_parser("serve", help=t("cli.cmd.serve"), description=t("cli.cmd.serve"))
    serve.add_argument("--host", default="127.0.0.1", help=t("cli.flag.host"))
    serve.add_argument("--port", type=int, default=8010, help=t("cli.flag.port"))
    serve.add_argument("--with-runner", action="store_true", help=t("cli.flag.with_runner"))
    serve.set_defaults(op="serve")
    archive = parent(()).add_parser(
        "import-archive", help=t("cli.cmd.import_archive"), description=t("cli.cmd.import_archive")
    )
    archive.add_argument("path", metavar="PATH", type=Path, help=t("cli.flag.path"))
    archive.set_defaults(op="import_archive")
    import_module("agents_debate.faces.compose").add(parent, t)
    for name in ("runner", "provision", "migrate", "bridge"):  # main() runs these first
        parent(()).add_parser(name, help=t(f"cli.cmd.{name}"), add_help=False)
    parent(("mcp",)).add_parser("serve", help=t("cli.cmd.mcp_serve")).set_defaults(op="mcp")
    return root


def _leaf_arguments(leaf: Parser, cap: Cap, t: Any) -> None:
    fields = cap.req.model_fields
    for name, info in fields.items():
        if name == "password":  # read by request_fields, never a flag
            continue
        flag, help_ = "--" + name.replace("_", "-"), t(f"cli.flag.{name}")
        if name in POSITIONAL and info.is_required():
            leaf.add_argument(name, metavar=POSITIONAL[name], help=help_)
        elif name == "seats":
            leaf.add_argument("--seat", dest="seats", action="append", help=help_,
                              metavar="NAME:STANCE:KIND[:AGENT_OR_MODEL]")  # fmt: skip
        elif name == "config":
            leaf.add_argument("--config", metavar="FILE", help=help_)
        elif name == "credential":  # agents register --kind a2a: read, never echoed
            leaf.add_argument("--credential-stdin", dest=name, action="store_true", help=help_)
        elif name == "language":  # auto is sent as null: settled from the topic again
            leaf.add_argument(flag, dest=name, choices=["en", "zh", "auto"],
                              help=t("cli.flag.language_auto"))  # fmt: skip
        elif info.annotation is bool:
            leaf.add_argument(flag, dest=name, action="store_true", help=help_)
        elif getattr(info.annotation, "__origin__", None) is list:  # repeat the flag
            leaf.add_argument(flag, dest=name, action="append", help=help_)
        else:
            kind = int if info.annotation is int else str
            leaf.add_argument(flag, dest=name, type=kind, help=help_)
    if "seats" in fields and "config" in fields:  # the shorthands of design 20 section 5.1
        leaf.add_argument("--judge", metavar="KIND", help=t("cli.flag.judge"))
        leaf.add_argument("--rounds", type=int, help=t("cli.flag.rounds"))
        leaf.add_argument("--no-web-search", action="store_true", help=t("cli.flag.no_web_search"))
    if cap.destructive:
        leaf.add_argument("--yes", action="store_true", help=t("cli.flag.yes"))


def request_fields(cap: Cap, ns: argparse.Namespace, parser: Parser) -> dict[str, Any]:
    """The request body of one leaf: the values given, files read, shorthands folded in."""
    given = {name: getattr(ns, name, None) for name in cap.req.model_fields}
    data = {name: v for name, v in given.items() if v is not None and v is not False}  # 0 is sent
    if data.get("language") == "auto":
        data["language"] = None
    if isinstance(data.get("brief"), str) and data["brief"].startswith("@"):
        data["brief"] = _read(data["brief"][1:], parser)
    if cap.id == "turns.submit" and data["text"].startswith("@"):  # a speech from a file
        data["text"] = _read(data["text"][1:], parser)
    elif cap.id == "turns.submit" and data["text"] == "-":
        data["text"] = sys.stdin.read()
    if "seats" in data:
        data["seats"] = [_seat(spec, parser) for spec in data["seats"]]
    if "config" in data:
        try:
            data["config"] = json.loads(_read(data["config"], parser))
        except ValueError:
            parser.error(tr("cli.error.bad_config", parser.lang, path=ns.config))
    if getattr(ns, "rounds", None) is not None or getattr(ns, "no_web_search", False):
        config = data.setdefault("config", {})
        if ns.rounds is not None:
            config["rounds"] = ns.rounds
        if ns.no_web_search:
            config["web_search"] = False
    if getattr(ns, "judge", None):
        data.setdefault("seats", []).append({"name": "Judge", "stance": "judge", "kind": ns.judge})
    if "email" in cap.req.model_fields and "email" not in data and sys.stdin.isatty():
        data["email"] = input(tr("cli.auth.email", parser.lang)).strip()
    for secret in ("password", "credential"):  # never a flag value: asked, or a line of stdin
        if secret in cap.req.model_fields and (secret == "password" or data.pop(secret, False)):
            if sys.stdin.isatty():  # a password on every call, also for every key (F1)
                value = getpass.getpass(tr(f"cli.auth.{secret}", parser.lang))
            else:
                value = sys.stdin.readline().rstrip("\r\n")
            if value:  # none: the API says the field is required
                data[secret] = value
    return data


def _read(path: str, parser: Parser) -> str:
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except OSError:
        parser.error(tr("cli.error.unreadable", parser.lang, path=path))


def _seat(spec: str, parser: Parser) -> dict[str, str]:
    """``NAME:STANCE:KIND[:AGENT_OR_MODEL]``, split on the first three colons: the fourth part
    names a connected or a2a seat's agent, else a CLI seat's model."""
    parts = spec.split(":", 3)
    if len(parts) < 3:
        parser.error(tr("cli.error.bad_seat", parser.lang, value=spec))
    last = "agent" if parts[2] in ("connected", "a2a") else "model"
    return dict(zip(("name", "stance", "kind", last), parts))


def _width(text: str) -> int:
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in text)


def _cell(text: str, size: int) -> str:
    return text + " " * max(0, size - _width(text))


def _when(value: str | None) -> str:
    if not value:
        return "-"
    return datetime.fromisoformat(value).astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")


def _table(head: list[str], rows: list[list[str]]) -> None:
    rows = [[" ".join(value.split()) for value in row] for row in rows]  # one line per row
    sizes = [max(_width(row[i]) for row in [head, *rows]) for i in range(len(head))]
    for row in [head, *rows]:
        print("  ".join(_cell(value, size) for value, size in zip(row, sizes)).rstrip())


def _plain(body: dict, t: Any) -> None:
    """An agents_memory answer: its plain fields as lines, a list of records as a table."""
    for key, value in body.items():
        if isinstance(value, list):
            rows = [row for row in value if isinstance(row, dict)]
            head = [
                k for k, v in (rows[0] if rows else {}).items() if not isinstance(v, list | dict)
            ]
            _table(
                head,
                [["-" if row.get(k) is None else str(row.get(k)) for k in head] for row in rows],
            )
        elif value is not None and not isinstance(value, dict):
            print(t("cli.line", label=key, value=value))


def _show(cap: Cap, body: Any, lang: str) -> None:
    """Human output in the reader language; speech and topic text are never translated."""
    if cap.id == "result.get":  # the whole document as markdown; --json gives it as data
        print(_lines(body["markdown"]))
        return
    body = _clean(body)

    def t(key: str, **params: object) -> str:
        return tr(key, lang, **params)

    if cap.id == "debates.list":
        head = [t(f"cli.table.{name}") for name in ("id", "status", "language", "created", "title")]
        rows = [
            [d["id"], d["status"], d["language"] or "-", _when(d["created_at"]),
             (d["title"] or d["topic"])[:60]]
            for d in body["items"]
        ]  # fmt: skip
        _table(head, rows)
        if body.get("next_cursor"):
            print(t("cli.list.next", cursor=body["next_cursor"]))
    elif cap.id == "events.list":
        for event in body["items"]:
            print(f"{event['seq']}  {event['type']}  {event['payload'].get('text') or ''}".rstrip())
    elif cap.id == "system.doctor":
        for check in body["checks"]:
            state = t("cli.doctor.ok") if check["ok"] else check["cause"]
            print(t("cli.line", label=t("cli.doctor." + check["name"]), value=state))
    elif body is None:
        print(t("cli.done"))
    elif cap.id == "auth.login":
        print(t("cli.auth.signed_in", email=body["email"], until=_when(body["expires_at"])))
    elif "seats" not in body:
        _plain(body, t)
        if cap.id == "keys.create":
            print(t("cli.keys.shown_once"), file=sys.stderr)
    else:
        for name in ("id", "title", "topic", "status", "language", "created_by", "created_at"):
            value = _when(body[name]) if name == "created_at" else body[name]
            shown = value if value not in (None, "") else "-"
            print(t("cli.line", label=t("cli.field." + name), value=shown))
        print(t("cli.line", label=t("cli.field.seats"), value="").rstrip())
        for seat in body["seats"]:
            kind = ", ".join(filter(None, (seat["stance"], seat["kind"], seat["model"])))
            print(f"  {seat['position'] + 1}. {seat['name']} ({kind})")


def _fail(body: dict, status: int, as_json: bool, lang: str) -> int:
    error = body["error"]
    if as_json:
        print(json.dumps(body, ensure_ascii=False))
    else:
        error = _clean(error)
        print(error["message"], file=sys.stderr)
        for item in error.get("details", {}).get("fields", []):
            reason = tr(f"error.field.{item['reason']}", lang)
            print(f"  {item['field']}: {reason}", file=sys.stderr)
        hint = catalogue("zh" if lang == "zh" else "en").get(f"error.{error['code']}.hint")
        if hint:
            print(hint, file=sys.stderr)
    return exit_code(error["code"], status)


def credentials_path() -> Path:
    return Path.home() / ".config" / "agents_debate" / "credentials.json"


def _saved(url: str) -> str | None:
    """The session ``auth login`` saved, only for the API address it was saved for."""
    try:
        saved = json.loads(credentials_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(saved, dict) or saved.get("url") != url:
        return None
    token = saved.get("access_token")
    return token if isinstance(token, str) and token else None


def _save(url: str, body: dict) -> None:
    path = credentials_path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(handle, "w", encoding="utf-8") as out:
        json.dump({"url": url, "access_token": body["access_token"],
                   **{k: body.get(k) for k in SESSION_FIELDS}}, out)  # fmt: skip
    path.chmod(0o600)  # a file that existed keeps its old mode on open


def _url(ns: argparse.Namespace) -> str:
    return (ns.url or os.environ.get("AGENTS_DEBATE_URL") or DEFAULT_URL).rstrip("/")


def _token(ns: argparse.Namespace, url: str, seat: bool = False) -> str | None:
    """``--api-key-stdin``, ``AGENTS_MEMORY_API_KEY``, then the saved session (design 20 5.2);
    for a ``turns`` leaf the seat token comes first."""
    if seat and os.environ.get("AGENTS_DEBATE_SEAT_TOKEN", "").strip():
        return os.environ["AGENTS_DEBATE_SEAT_TOKEN"].strip()
    if ns.api_key_stdin:
        return sys.stdin.readline().strip() or None
    return os.environ.get("AGENTS_MEMORY_API_KEY", "").strip() or _saved(url)


def client_for(ns: argparse.Namespace, lang: str, seat: bool = False) -> Client:
    url = _url(ns)
    return Client(url, _token(ns, url, seat), "en" if ns.json else lang)


def run_leaf(cap: Cap, ns: argparse.Namespace, parser: Parser, lang: str) -> int:
    if ns.api_key_stdin and "password" in cap.req.model_fields:  # both would read stdin
        parser.error(tr("cli.error.stdin_twice", lang))
    fields = request_fields(cap, ns, parser)
    if cap.destructive and not ns.yes:
        if not sys.stdin.isatty():
            return _fail(error_body("CONFIRMATION_REQUIRED", lang), 400, ns.json, lang)
        if input(tr("cli.confirm", lang)).strip().lower() not in ("y", "yes"):
            return _fail(error_body("CONFIRMATION_REQUIRED", lang), 400, ns.json, lang)
    workspace = ns.workspace or os.environ.get("AGENTS_MEMORY_WORKSPACE_ID") or None
    client = client_for(ns, lang, seat=cap.id.startswith("turns."))
    try:
        status, body = client.call(cap, fields, workspace)
    except (URLError, OSError):
        print(tr("cli.error.unreachable", lang, url=client.url), file=sys.stderr)
        return 4
    finally:
        if cap.id == "auth.logout":  # signing out always forgets the saved session
            credentials_path().unlink(missing_ok=True)
    if status >= 400:
        return _fail(body, status, ns.json, lang)
    if cap.id == "auth.login":
        _save(client.url, body)
        body = {key: body.get(key) for key in SESSION_FIELDS}
    if ns.json:
        if body is not None:
            print(json.dumps(body, ensure_ascii=False))
    else:
        _show(cap, body, lang)
    return 4 if cap.id == "system.doctor" and not body["ok"] else 0


def _serve(ns: argparse.Namespace, lang: str) -> int:
    """``serve``; ``--with-runner`` (development) adds a runner child, on loopback only (B10)."""
    serve = import_module("agents_debate.faces.http").serve
    if not ns.with_runner:
        return int(serve(ns.host, ns.port))
    if ns.host not in ("127.0.0.1", "::1", "localhost"):
        print(tr("cli.serve.with_runner_loopback", lang), file=sys.stderr)
        return 2
    runner = subprocess.Popen([sys.executable, "-m", "agents_debate", "runner"])
    # uvicorn raises a caught SIGTERM again after its shutdown; exit then, so the finally runs.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(128 + signal.SIGTERM))
    try:
        return int(serve(ns.host, ns.port))
    finally:
        runner.terminate()  # SIGTERM: the runner puts its debates back in the queue
        runner.wait(timeout=60)


def main(argv: list[str] | None = None) -> NoReturn:
    argv = list(sys.argv[1:] if argv is None else argv)
    lang = reader_lang(argv)
    first, given = 0, {}
    while first < len(argv) and argv[first].startswith("-"):  # global flags may come first
        flag, eq, value = argv[first].partition("=")
        if flag in GLOBAL_VALUES and not eq:
            value, first = (argv[first + 1 : first + 2] or [""])[0], first + 1
        given[flag] = value
        first += 1
    if argv[first : first + 1] and argv[first] in OPERATOR:
        word, rest = argv[first], argv[first + 1 :]
        os.environ["AGENTS_DEBATE_LANG"] = lang  # what --lang chose, for their own reader
        for flag, name in (("--url", "AGENTS_DEBATE_URL"),
                           ("--workspace", "AGENTS_MEMORY_WORKSPACE_ID")):  # fmt: skip
            if given.get(flag):  # the global flags reach the command (its own flag still wins)
                os.environ[name] = given[flag]
        module = "bridges" if word == "bridge" else word
        sys.exit(import_module(f"agents_debate.{module}").main(rest))  # operator one-shots
    parser = build_parser(lang)
    ns = parser.parse_args(argv)
    try:
        if getattr(ns, "op", None) == "serve":
            sys.exit(_serve(ns, lang))
        if getattr(ns, "op", None) in ("run", "seat", "watch"):
            compose = import_module("agents_debate.faces.compose")
            sys.exit(getattr(compose, ns.op)(ns, parser, lang))
        if getattr(ns, "op", None) == "mcp":
            mcp = import_module("agents_debate.faces.mcp")
            sys.exit(mcp.serve_stdio(client_for(ns, lang), lang))
        if getattr(ns, "op", None) == "import_archive":
            importer = import_module("agents_debate.import_archive")
            workspace = ns.workspace or os.environ.get("AGENTS_MEMORY_WORKSPACE_ID") or None
            try:
                sys.exit(importer.run(ns.path, _token(ns, _url(ns)), workspace, lang, ns.json))
            except ApiError as exc:
                sys.exit(_fail(exc.envelope(lang, None), exc.status, ns.json, lang))
        if not hasattr(ns, "cap"):
            ns.help_of.print_help(sys.stderr)
            sys.exit(2)
        sys.exit(run_leaf(ns.cap, ns, parser, lang))
    except KeyboardInterrupt:
        sys.exit(130)
