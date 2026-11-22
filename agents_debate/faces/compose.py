"""The two CLI compositions (design 20 section 5.1): client-side chains of capabilities.

``run TOPIC [create flags] [--timeout S]`` creates and starts a debate, follows its events on
stderr, takes the caller's own human seats from the terminal when their turn is offered (the
person types the speech; a closed stdin declines it), and ends with the result: the
``result.get`` body on stdout with ``--json``. Exit 0 completed, 10 stopped, 11 failed, 12 when
``--timeout`` ran out (the debate goes on).

``seat --agent NAME --provider claude_code [--once]`` seats the agent CLI logged in on this
machine in a connected seat. It holds a seat token only (``sk_ad_seat_``, ruling B5), read from
``--seat-token-stdin``, a ``--seat-token-file`` nobody else may read (mode 600), or
``AGENTS_DEBATE_SEAT_TOKEN``; it refuses any other credential. It runs the read canary first
(E13), then loops: ``turns.next`` (25 s long poll, also the heartbeat), the local CLI in a
scratch folder with the product's sandbox flags, ``turns.submit`` (retried on a network error
until the deadline) or ``turns.decline`` with the CLI's error code. Exit 0 when stopped by the
user or after one turn with ``--once``. No ``--model`` (ruling F4): the CLI's own default.
"""

from __future__ import annotations

import argparse
import json
import os
import stat
import sys
import time
from datetime import UTC, datetime
from typing import Any
from urllib.error import URLError

from ..errors import exit_code
from ..i18n import tr
from ..service.registry import BY_ID

SEAT_PREFIX = "sk_ad_seat_"
END_EXIT = {"completed": 0, "stopped": 10, "failed": 11}
RETRY_S = 5.0


def add(commands: Any, t: Any) -> None:
    """The ``run`` and ``seat`` leaves of the tree."""
    from .cli import _leaf_arguments

    run = commands.add_parser("run", help=t("cli.cmd.run"), description=t("cli.cmd.run"))
    _leaf_arguments(run, BY_ID["debates.create"], t)
    for action in run._actions:  # run always starts the debate
        if action.dest == "start":
            action.help = argparse.SUPPRESS
    run.add_argument("--timeout", type=int, metavar="S", help=t("cli.flag.timeout"))
    run.set_defaults(op="run")
    seat = commands.add_parser("seat", help=t("cli.cmd.seat"), description=t("cli.cmd.seat"))
    seat.add_argument("--agent", required=True, metavar="NAME", help=t("cli.flag.agent"))
    seat.add_argument("--provider", choices=["claude_code", "codex"], default="claude_code",
                      help=t("cli.flag.seat_provider"))  # fmt: skip
    seat.add_argument("--once", action="store_true", help=t("cli.flag.once"))
    seat.add_argument("--seat-token-stdin", action="store_true", help=t("cli.flag.token_stdin"))
    seat.add_argument("--seat-token-file", metavar="PATH", help=t("cli.flag.token_file"))
    seat.set_defaults(op="seat")


def _say(key: str, lang: str, **params: object) -> None:
    print(tr(key, lang, **params), file=sys.stderr, flush=True)


def _call(client: Any, cap_id: str, fields: dict, workspace: str | None) -> tuple[int, Any]:
    """One call; a network error is status 0, so the caller decides whether to retry."""
    try:
        status, body = client.call(BY_ID[cap_id], fields, workspace)
        return int(status), body
    except (URLError, OSError):
        return 0, None


# -- run -------------------------------------------------------------------------------------


def run(ns: argparse.Namespace, parser: Any, lang: str) -> int:
    from .cli import _clean, _fail, client_for, request_fields

    create = BY_ID["debates.create"]
    workspace = ns.workspace or os.environ.get("AGENTS_MEMORY_WORKSPACE_ID") or None
    client = client_for(ns, lang)
    fields = {**request_fields(create, ns, parser), "start": True}
    status, debate = _call(client, "debates.create", fields, workspace)
    if status == 0:
        print(tr("cli.error.unreachable", lang, url=client.url), file=sys.stderr)
        return 4
    if status >= 400:
        return _fail(debate, status, ns.json, lang)
    debate_id = debate["id"]
    mine = {s["id"] for s in debate["seats"] if s["kind"] == "human" and s.get("user_id")}
    _say("cli.run.started", lang, id=debate_id)
    until = time.monotonic() + ns.timeout if ns.timeout else None
    after, end = 0, None
    while end is None:
        if until is not None and time.monotonic() >= until:
            _say("cli.run.timeout", lang, id=debate_id)
            return 12
        status, page = _call(client, "events.list",
                             {"debate_id": debate_id, "after_seq": after, "wait_s": 25,
                              "limit": 200}, workspace)  # fmt: skip
        if status == 0 or status >= 500 or status == 429:
            time.sleep(RETRY_S)
            continue
        if status >= 400:
            return _fail(page, status, ns.json, lang)
        for event in _clean(page["items"]):
            after = event["seq"]
            print(event_line(event, lang), file=sys.stderr, flush=True)
            if event["type"] == "turn.offered" and event["seat_id"] in mine:
                _human_turn(client, debate_id, event["seat_id"], workspace, lang)
            if event["type"] == "debate.completed":
                end = event["payload"].get("status", "failed")
    status, result = _call(client, "result.get", {"debate_id": debate_id}, workspace)
    if ns.json:
        print(json.dumps(result if status == 200 else {"debate_id": debate_id, "status": end}))
    elif status == 200:
        print(_clean(result.get("markdown") or ""))
    return END_EXIT.get(end, 11)


def event_line(event: dict, lang: str) -> str:
    """One event for a person: a failed speech by its outcome text (``speech_outcome.<CODE>``)."""
    payload = event["payload"]
    code = payload.get("code")
    text = tr(f"speech_outcome.{code}", lang) if code else payload.get("text") or ""
    return f"#{event['seq']} {event['type']} {text or payload.get('reason') or ''}".rstrip()


def _human_turn(
    client: Any, debate_id: str, seat_id: str, workspace: str | None, lang: str
) -> None:
    """The caller's own human seat: the speech comes from the terminal, ended by an empty line."""
    status, turn = _call(client, "turns.next",
                         {"debate_id": debate_id, "seat_id": seat_id}, workspace)  # fmt: skip
    if status != 200:
        return
    _say("cli.run.your_turn", lang, round=turn["round"], stage=turn["stage"], seat=turn["seat"])
    lines: list[str] = []
    for line in sys.stdin:
        if not line.strip():
            break
        lines.append(line.rstrip("\n"))
    fields = {"turn_id": turn["turn_id"], "turn_token": turn["turn_token"]}
    text = "\n".join(lines).strip()
    if text:
        _call(client, "turns.submit", {**fields, "text": text}, workspace)
    else:
        _call(client, "turns.decline", {**fields, "reason": "no text"}, workspace)


# -- seat ------------------------------------------------------------------------------------


def seat_token(ns: argparse.Namespace, lang: str) -> str | None:
    """The seat token from stdin, a mode-600 file or the environment; None after a refusal."""
    if ns.seat_token_stdin:
        token = sys.stdin.readline().strip()
    elif ns.seat_token_file:
        try:
            mode = os.stat(ns.seat_token_file).st_mode
            if mode & (stat.S_IRWXG | stat.S_IRWXO):
                _say("cli.seat.file_mode", lang, path=ns.seat_token_file)
                return None
            with open(ns.seat_token_file, encoding="utf-8") as handle:
                token = handle.readline().strip()
        except OSError:
            _say("cli.error.unreadable", lang, path=ns.seat_token_file)
            return None
    else:
        token = os.environ.get("AGENTS_DEBATE_SEAT_TOKEN", "").strip()
    if not token.startswith(SEAT_PREFIX):  # never a member's key beside an agent CLI (B5)
        _say("cli.seat.no_token", lang)
        return None
    return token


def seat(ns: argparse.Namespace, lang: str) -> int:
    from ..runner.canary import REFUSED, claude_read_canary
    from .cli import Client, _url

    if ns.provider == "codex":  # D6, E13: there is no read canary for Codex yet
        _say("cli.runner.codex_off", lang)
        return 2
    token = seat_token(ns, lang)
    if token is None:
        return 2
    verdict, lines = claude_read_canary()
    if verdict != REFUSED:
        print("\n".join(lines), file=sys.stderr)
        _say("cli.runner.canary_failed", lang, kind=ns.provider)
        return 1
    client = Client(_url(ns), token, "en" if ns.json else lang)
    workspace = ns.workspace or os.environ.get("AGENTS_MEMORY_WORKSPACE_ID") or None
    try:
        while True:
            _say("cli.seat.waiting", lang)
            status, turn = _call(client, "turns.next", {"agent_id": ns.agent, "wait_s": 25},
                                 workspace)  # fmt: skip
            if status in (0, 429) or status >= 500:
                time.sleep(RETRY_S)
                continue
            if status >= 400:
                print(turn["error"]["message"], file=sys.stderr)
                return exit_code(turn["error"]["code"], status)
            if status == 204 or turn is None:
                continue
            _speak(client, turn, workspace, lang)
            if ns.once:
                return 0
    except KeyboardInterrupt:
        return 0


def _speak(client: Any, turn: dict, workspace: str | None, lang: str) -> None:
    from ..providers.claude_code_provider import ClaudeCodeProvider

    _say("cli.seat.turn", lang, turn=turn["turn_id"], round=turn["round"], stage=turn["stage"])
    deadline = datetime.fromisoformat(turn["deadline_at"])
    left = int((deadline - datetime.now(UTC)).total_seconds())
    provider = ClaudeCodeProvider(
        web_search=bool(turn["policy"].get("web_search")), timeout=max(10, left - 10)
    )
    try:
        result = provider.call_agent(turn["instruction"], turn["system_prompt"] or None)
    finally:
        provider.cleanup()
    fields = {"turn_id": turn["turn_id"], "turn_token": turn["turn_token"]}
    if result.success:
        fields["text"] = result.result
        cap = "turns.submit"
    else:
        fields["reason"] = "AGENT_FAILED"
        cap = "turns.decline"
    while datetime.now(UTC) < deadline:  # the speech is kept and sent again (B17)
        status, body = _call(client, cap, fields, workspace)
        if status == 200:
            _say("cli.seat.submitted" if result.success else "cli.seat.declined", lang)
            return
        if status not in (0, 429) and status < 500:
            print(body["error"]["message"], file=sys.stderr)
            return
        time.sleep(RETRY_S)
    _say("cli.seat.late", lang)
