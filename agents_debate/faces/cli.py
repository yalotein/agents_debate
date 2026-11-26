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
``bridge feishu``, ``mcp serve`` and ``import-archive``. ``run``, ``seat``, ``debates watch`` and
``debates export`` are compositions (``compose.py``, ``export.py``). The ``turns`` leaves use
``AGENTS_DEBATE_SEAT_TOKEN`` when it is set, never a member's key beside it.
Nothing here imports a web framework or a database driver at module level.
"""

from __future__ import annotations

import argparse
import getpass
import json
import os
import signal
import subprocess
import sys
from collections.abc import Callable
from importlib import import_module
from pathlib import Path
from typing import Any, NoReturn
from urllib.error import URLError

from .. import __version__
from ..errors import ApiError, error_body
from ..i18n import catalogue, reader_lang, tr
from ..service.registry import CAPS, Cap
from .cli_client import (
    DEFAULT_URL,
    OPENER,
    SESSION_FIELDS,
    TIMEOUT,
    Client,
    _json,
    _save,
    _saved,
    _token,
    _url,
    client_for,
    credentials_path,
)
from .cli_format import _cell, _fail, _plain, _show, _table, _when, _width, format_result_markdown
from .term import _clean, _lines

__all__ = [
    "DEFAULT_URL",
    "GLOBAL_VALUES",
    "OPENER",
    "OPERATOR",
    "POSITIONAL",
    "SESSION_FIELDS",
    "TIMEOUT",
    "Client",
    "Parser",
    "_cell",
    "_clean",
    "_fail",
    "_json",
    "_leaf_arguments",
    "_lines",
    "_plain",
    "_save",
    "_saved",
    "_seat",
    "_show",
    "_table",
    "_token",
    "_url",
    "_when",
    "_width",
    "build_parser",
    "client_for",
    "credentials_path",
    "format_result_markdown",
    "main",
    "request_fields",
    "run_leaf",
]

POSITIONAL = {
    "topic": "TOPIC", "debate_id": "ID", "name": "NAME", "user": "USER", "user_id": "USER",
    "invite_id": "INVITE", "key_id": "KEY", "text": "TEXT", "agent_id": "NAME", "turn_id": "TURN",
    "token_id": "TOKEN", "seat_id": "SEAT",
}  # fmt: skip
GLOBAL_VALUES = ("--lang", "--url", "--workspace")  # the global flags that take a value
OPERATOR = ("provision", "migrate", "runner", "bridge")  # parse their own words; main() runs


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
    serve.add_argument("--kinds", help=t("cli.flag.kinds_with_runner"))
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


def _help(cap: Cap, name: str, t: Callable[[str], str]) -> str:
    """A command's own text for one of its fields (``cli.own.<capability>.<field>``, for a field
    that means something else under another command: I-062), else the text every command with
    that field shares (``cli.flag.<field>``)."""
    own = f"cli.own.{cap.id}.{name}"
    return t(own) if own in catalogue("en") else t(f"cli.flag.{name}")


def _leaf_arguments(leaf: Parser, cap: Cap, t: Callable[[str], str]) -> None:
    fields = cap.req.model_fields
    for name, info in fields.items():
        if name == "password":  # read by request_fields, never a flag
            continue
        flag, help_ = "--" + name.replace("_", "-"), _help(cap, name, t)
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
    if cap.id == "result.get":  # design 20 section 5.1: CLI display format (NEW-210)
        leaf.add_argument(
            "--format", dest="format", choices=["json", "md"], help=t("cli.flag.format")
        )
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
    fmt = getattr(ns, "format", None) if cap.id == "result.get" else None
    if fmt == "json" or (ns.json and fmt != "md"):
        if body is not None:
            print(json.dumps(body, ensure_ascii=False))
    else:
        _show(cap, body, lang)
    return 4 if cap.id == "system.doctor" and not body["ok"] else 0


def _serve(ns: argparse.Namespace, lang: str) -> int:
    """``serve``; ``--with-runner`` (development) adds a runner child, on loopback only (B10),
    which offers the kinds ``--kinds`` names, and ``claude_code`` alone when none is (I-074)."""
    http_mod = import_module("agents_debate.faces.http")
    if ns.with_runner and ns.host not in ("127.0.0.1", "::1", "localhost"):
        print(tr("cli.serve.with_runner_loopback", lang), file=sys.stderr)
        return 2
    if ns.kinds and not ns.with_runner:  # kinds go to a runner, and none is started
        print(tr("cli.serve.kinds_without_runner", lang), file=sys.stderr)
        return 2
    code = int(http_mod.preflight(lang))  # ruling F57: fail clearly when agents_memory is down
    if code != 0:
        return code
    if not ns.with_runner:
        return int(http_mod.serve(ns.host, ns.port, lang=lang, checked=True))
    kinds = ["--kinds", ns.kinds] if ns.kinds else []  # none: the runner's own default
    runner = subprocess.Popen([sys.executable, "-m", "agents_debate", "runner", *kinds])
    # uvicorn raises a caught SIGTERM again after its shutdown; exit then, so the finally runs.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(128 + signal.SIGTERM))
    try:
        return int(http_mod.serve(ns.host, ns.port, lang=lang, checked=True))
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
        if getattr(ns, "op", None) == "export":
            exporter = import_module("agents_debate.faces.export")
            sys.exit(exporter.export(ns, parser, lang))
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
