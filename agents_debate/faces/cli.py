"""The CLI face: one argparse tree built from ``CAPS`` (design 20 section 5).

``agents-debate`` is a client of the HTTP API: each capability leaf sends one request to
``--url`` and prints the answer, the body itself with ``--json``. Abbreviations are off on every
parser; an unknown word, or no command, exits 2. The reader language (``--lang``, then
``AGENTS_DEBATE_LANG``, then ``LANG``) is read before the parser is built, so help and usage
errors use it; ``--json`` asks the server for English so scripts see stable text.

Operator commands are not capabilities: ``serve``, ``provision``, ``migrate``, ``mcp serve``,
and ``legacy`` (the old wizard, quick and demo modes, until Wave 5 deletes them). Nothing here
imports a web framework or a database driver at module level.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import unicodedata
from datetime import UTC, datetime
from importlib import import_module
from typing import Any, NoReturn
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from .. import __version__
from ..errors import error_body, exit_code
from ..i18n import catalogue, reader_lang, tr
from ..service.registry import CAPS, Cap

DEFAULT_URL = "http://127.0.0.1:8010"
POSITIONAL = {"topic": "TOPIC", "debate_id": "ID"}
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

    def call(self, cap: Cap, fields: dict[str, Any], workspace: str | None) -> tuple[int, Any]:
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
        headers = {"Accept": "application/json", "X-AD-Lang": self.lang}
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
    serve.set_defaults(op="serve")
    for name in ("provision", "migrate", "legacy"):  # main() runs these before the tree parses
        parent(()).add_parser(name, help=t(f"cli.cmd.{name}"), add_help=False)
    parent(("mcp",)).add_parser("serve", help=t("cli.cmd.mcp_serve")).set_defaults(op="mcp")
    return root


def _leaf_arguments(leaf: Parser, cap: Cap, t: Any) -> None:
    fields = cap.req.model_fields
    for name, info in fields.items():
        flag, help_ = "--" + name.replace("_", "-"), t(f"cli.flag.{name}")
        if name in POSITIONAL and info.is_required():
            leaf.add_argument(name, metavar=POSITIONAL[name], help=help_)
        elif name == "seats":
            leaf.add_argument("--seat", dest="seats", action="append", help=help_,
                              metavar="NAME:STANCE:KIND[:MODEL]")  # fmt: skip
        elif name == "config":
            leaf.add_argument("--config", metavar="FILE", help=help_)
        elif info.annotation is bool:
            leaf.add_argument(flag, dest=name, action="store_true", help=help_)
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
    if isinstance(data.get("brief"), str) and data["brief"].startswith("@"):
        data["brief"] = _read(data["brief"][1:], parser)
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
    return data


def _read(path: str, parser: Parser) -> str:
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except OSError:
        parser.error(tr("cli.error.unreadable", parser.lang, path=path))


def _seat(spec: str, parser: Parser) -> dict[str, str]:
    """``NAME:STANCE:KIND[:MODEL]``, split on the first three colons."""
    parts = spec.split(":", 3)
    if len(parts) < 3:
        parser.error(tr("cli.error.bad_seat", parser.lang, value=spec))
    return dict(zip(("name", "stance", "kind", "model"), parts))


def _width(text: str) -> int:
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in text)


def _cell(text: str, size: int) -> str:
    return text + " " * max(0, size - _width(text))


def _when(value: str | None) -> str:
    if not value:
        return "-"
    return datetime.fromisoformat(value).astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")


def _show(cap: Cap, body: Any, lang: str) -> None:
    """Human output in the reader language; speech and topic text are never translated."""

    def t(key: str, **params: object) -> str:
        return tr(key, lang, **params)

    if cap.id == "debates.list":
        head = [t(f"cli.table.{name}") for name in ("id", "status", "language", "created", "title")]
        rows = [
            [d["id"], d["status"], d["language"] or "-", _when(d["created_at"]),
             (d["title"] or d["topic"])[:60]]
            for d in body["items"]
        ]  # fmt: skip
        sizes = [max(_width(row[i]) for row in [head, *rows]) for i in range(len(head))]
        for row in [head, *rows]:
            print("  ".join(_cell(value, size) for value, size in zip(row, sizes)).rstrip())
        if body.get("next_cursor"):
            print(t("cli.list.next", cursor=body["next_cursor"]))
    elif cap.id == "system.doctor":
        for check in body["checks"]:
            state = t("cli.doctor.ok") if check["ok"] else check["cause"]
            print(t("cli.line", label=t("cli.doctor." + check["name"]), value=state))
    elif body is None:
        print(t("cli.done"))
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
        print(error["message"], file=sys.stderr)
        for item in error.get("details", {}).get("fields", []):
            reason = tr(f"error.field.{item['reason']}", lang)
            print(f"  {item['field']}: {reason}", file=sys.stderr)
        hint = catalogue("zh" if lang == "zh" else "en").get(f"error.{error['code']}.hint")
        if hint:
            print(hint, file=sys.stderr)
    return exit_code(error["code"], status)


def _token(ns: argparse.Namespace) -> str | None:
    """``--api-key-stdin``, then ``AGENTS_MEMORY_API_KEY`` (design 20 section 5.2)."""
    if ns.api_key_stdin:
        return sys.stdin.readline().strip() or None
    return os.environ.get("AGENTS_MEMORY_API_KEY", "").strip() or None


def client_for(ns: argparse.Namespace, lang: str) -> Client:
    url = ns.url or os.environ.get("AGENTS_DEBATE_URL") or DEFAULT_URL
    return Client(url, _token(ns), "en" if ns.json else lang)


def run_leaf(cap: Cap, ns: argparse.Namespace, parser: Parser, lang: str) -> int:
    fields = request_fields(cap, ns, parser)
    if cap.destructive and not ns.yes:
        if not sys.stdin.isatty():
            return _fail(error_body("CONFIRMATION_REQUIRED", lang), 400, ns.json, lang)
        if input(tr("cli.confirm", lang)).strip().lower() not in ("y", "yes"):
            return _fail(error_body("CONFIRMATION_REQUIRED", lang), 400, ns.json, lang)
    workspace = ns.workspace or os.environ.get("AGENTS_MEMORY_WORKSPACE_ID") or None
    try:
        status, body = client_for(ns, lang).call(cap, fields, workspace)
    except (URLError, OSError):
        print(tr("cli.error.unreachable", lang, url=ns.url or DEFAULT_URL), file=sys.stderr)
        return 4
    if status >= 400:
        return _fail(body, status, ns.json, lang)
    if ns.json:
        if body is not None:
            print(json.dumps(body, ensure_ascii=False))
    else:
        _show(cap, body, lang)
    return 4 if cap.id == "system.doctor" and not body["ok"] else 0


def main(argv: list[str] | None = None) -> NoReturn:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["legacy"]:  # the old modes parse their own words (Waves 4 and 5 only)
        sys.argv = ["agents-debate legacy", *argv[1:]]
        import_module("agents_debate.cli").main()
        sys.exit(0)
    if argv[:1] in (["provision"], ["migrate"]):  # operator one-shots, before anything else
        sys.exit(import_module(f"agents_debate.{argv[0]}").main(argv[1:]))
    lang = reader_lang(argv)
    parser = build_parser(lang)
    ns = parser.parse_args(argv)
    try:
        if getattr(ns, "op", None) == "serve":
            sys.exit(import_module("agents_debate.faces.http").serve(ns.host, ns.port))
        if getattr(ns, "op", None) == "mcp":
            mcp = import_module("agents_debate.faces.mcp")
            sys.exit(mcp.serve_stdio(client_for(ns, lang), lang))
        if not hasattr(ns, "cap"):
            ns.help_of.print_help(sys.stderr)
            sys.exit(2)
        sys.exit(run_leaf(ns.cap, ns, parser, lang))
    except KeyboardInterrupt:
        sys.exit(130)
