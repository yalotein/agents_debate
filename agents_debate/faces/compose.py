"""The three CLI compositions (design 20 section 5.1): client-side chains of capabilities.

``run TOPIC [create flags] [--no-publish] [--timeout S]`` creates and starts a debate, follows
its events on stderr, takes the caller's own human seats from the terminal when their turn is
offered (the person types the speech; a closed stdin declines it; the answer is sent again until
the turn's deadline, and a refusal, or a turn lost to its deadline, ends the command with the
error's exit code), publishes the ended debate to
memory with the caller's credential (``memory.publish``, ruling D3) unless ``--no-publish``, and
ends with the result: the ``result.get`` body on stdout with ``--json``. Exit 0 completed, 10 stopped, 11 failed, 12 when
``--timeout`` ran out (the debate goes on).

``debates watch ID [--from SEQ]`` follows a debate the same way (``follow``), on stdout and as
JSON lines with ``--json``, resuming after ``SEQ``; it exits 0 when the debate ends, and at once
after the newest event when it had already ended.

``seat --agent NAME --provider claude_code|codex [--once]`` seats an agent CLI logged in on this
machine in a connected seat. It holds a seat token only (``sk_ad_seat_``, ruling B5), read from
``--seat-token-stdin``, a ``--seat-token-file`` nobody else may read (mode 600), or
``AGENTS_DEBATE_SEAT_TOKEN``; it refuses any other credential. It runs the read canary of its
CLI first (E13; ``codex`` only with ``AD_ENABLE_CODEX=1``, ruling F35, and refused with the
runner's words and exit codes), then loops: ``turns.next`` (25 s long poll, also the heartbeat),
the local CLI through the engine's provider for ``--provider`` (its class, its sandbox, a scratch
folder of its own), ``turns.submit`` (retried on a network error until the deadline) or
``turns.decline`` with the failure's code: the provider's own where the outcome catalogue names
one, ``AGENT_TIMEOUT`` for a call that ran out of its time, and ``AGENT_FAILED`` for any other
failure. On Claude Code such a call never reaches the decline: the provider tries it once more,
and with the room less ten seconds that each attempt is given the turn's deadline passes first,
so the seat prints ``cli.seat.late`` and the hub's own deadline ends the turn ``AGENT_TIMEOUT``;
the Codex seat, whose provider tries once, is the one that declines in time. Exit 0 when stopped
by the user or after one turn with ``--once``. No ``--model`` (ruling F4): the CLI's own default.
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
from ..i18n import catalogue, tr
from ..service.registry import BY_ID
from .term import _clean

SEAT_PREFIX = "sk_ad_seat_"
END_EXIT = {"completed": 0, "stopped": 10, "failed": 11}
RETRY_S = 5.0
PUBLISH_WAITS = 5  # about 45 memory calls get through per wait; a later publish resumes the rest


def add(parent: Any, t: Any) -> None:
    """The ``run``, ``seat`` and ``debates watch`` leaves of the tree."""
    from .cli import _leaf_arguments

    commands = parent(())
    run = commands.add_parser("run", help=t("cli.cmd.run"), description=t("cli.cmd.run"))
    _leaf_arguments(run, BY_ID["debates.create"], t)
    for action in run._actions:  # run always starts the debate
        if action.dest == "start":
            action.help = argparse.SUPPRESS
    run.add_argument("--timeout", type=int, metavar="S", help=t("cli.flag.timeout"))
    run.add_argument("--no-publish", action="store_true", help=t("cli.flag.no_publish"))
    run.set_defaults(op="run")
    seat = commands.add_parser("seat", help=t("cli.cmd.seat"), description=t("cli.cmd.seat"))
    seat.add_argument("--agent", required=True, metavar="NAME", help=t("cli.flag.agent"))
    seat.add_argument("--provider", choices=["claude_code", "codex"], default="claude_code",
                      help=t("cli.flag.seat_provider"))  # fmt: skip
    seat.add_argument("--once", action="store_true", help=t("cli.flag.once"))
    seat.add_argument("--seat-token-stdin", action="store_true", help=t("cli.flag.token_stdin"))
    seat.add_argument("--seat-token-file", metavar="PATH", help=t("cli.flag.token_file"))
    seat.set_defaults(op="seat")
    watch = parent(("debates",)).add_parser(
        "watch", help=t("cli.cmd.watch"), description=t("cli.cmd.watch")
    )
    watch.add_argument("debate_id", metavar="ID", help=t("cli.flag.debate_id"))
    watch.add_argument("--from", dest="from_seq", type=int, default=0, metavar="SEQ",
                       help=t("cli.flag.from_seq"))  # fmt: skip
    watch.set_defaults(op="watch")
    from .export import add as add_export

    add_export(parent, t)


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
    from .cli import _fail, _lines, client_for, request_fields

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
    end = follow(client, ns, lang, debate_id, workspace, mine=mine)
    if isinstance(end, int):
        return end
    if not ns.no_publish:  # ruling D3: the host who ran it publishes it, with this credential
        _publish(client, debate_id, workspace, lang)
    status, result = _call(client, "result.get", {"debate_id": debate_id}, workspace)
    if ns.json:
        print(json.dumps(result if status == 200 else {"debate_id": debate_id, "status": end}))
    elif status == 200:
        print(_lines(result.get("markdown") or ""))
    return END_EXIT.get(end, 11)


def _publish(client: Any, debate_id: str, workspace: str | None, lang: str) -> None:
    """``memory publish ID``; a failure is said and the debate's own exit code stands. AM's rate
    limit is waited out a few times: each retry resumes where the last one stopped."""
    for waited in range(PUBLISH_WAITS + 1):
        status, body = _call(client, "memory.publish", {"debate_id": debate_id}, workspace)
        if status != 429 or waited == PUBLISH_WAITS:
            break
        details = body["error"].get("details") or {}
        wait = int(details.get("retry_after") or 60)
        _say("cli.run.publish_waiting", lang, seconds=wait, done=details.get("done", "-"),
             calls=details.get("calls", "-"))  # fmt: skip
        time.sleep(wait)
    if status == 200:
        _say("cli.run.published", lang, **body["counts"])
    else:
        message = body["error"]["message"] if status else client.url
        _say("cli.run.publish_failed", lang, message=_clean(message))


def follow(
    client: Any,
    ns: argparse.Namespace,
    lang: str,
    debate_id: str,
    workspace: str | None,
    after: int = 0,
    mine: set | None = None,
    ended: bool = False,
    out: Any = None,
) -> str | int:
    """Print each event after ``after`` as it arrives (``events.list`` long poll), other
    people's text made terminal-safe, until ``debate.completed``: its status. With ``ended``
    (the debate is over) it stops at the newest event: ``"ended"``. An int is an exit code: an
    error, or ``--timeout`` ran out. ``mine``: the caller's human seats, answered here."""
    from .cli import _fail

    timeout = getattr(ns, "timeout", None)
    until = time.monotonic() + timeout if timeout else None
    while True:
        if until is not None and time.monotonic() >= until:
            _say("cli.run.timeout", lang, id=debate_id)
            return 12
        status, page = _call(client, "events.list",
                             {"debate_id": debate_id, "after_seq": after,
                              "wait_s": 0 if ended else 25, "limit": 200}, workspace)  # fmt: skip
        if status == 0 or status >= 500 or status == 429:
            time.sleep(RETRY_S)
            continue
        if status >= 400:
            return _fail(page, status, ns.json, lang)
        for event in _clean(page["items"]):
            after = event["seq"]
            as_json = out is not None and ns.json  # run keeps stdout for the result
            line = json.dumps(event, ensure_ascii=False) if as_json else event_line(event, lang)
            print(line, file=out or sys.stderr, flush=True)
            if event["type"] == "turn.offered" and event["seat_id"] in (mine or ()):
                code = _human_turn(client, debate_id, event["seat_id"], workspace, lang, ns.json,
                                   event["payload"].get("deadline_at"))  # fmt: skip
                if code is not None:
                    return code
            if event["type"] == "debate.completed":
                return str(event["payload"].get("status", "failed"))
        if ended and after >= page["last_seq"]:
            return "ended"


def watch(ns: argparse.Namespace, parser: Any, lang: str) -> int:
    """``debates watch ID [--from SEQ]``: follow a debate live on stdout (JSON lines with
    ``--json``), resuming after ``SEQ``; exit 0 when the debate ends (design 20 section 5.1)."""
    from .cli import _fail, client_for

    workspace = ns.workspace or os.environ.get("AGENTS_MEMORY_WORKSPACE_ID") or None
    client = client_for(ns, lang)
    status, debate = _call(client, "debates.get", {"debate_id": ns.debate_id}, workspace)
    if status == 0:
        print(tr("cli.error.unreachable", lang, url=client.url), file=sys.stderr)
        return 4
    if status >= 400:
        return _fail(debate, status, ns.json, lang)
    ended = debate["status"] in END_EXIT
    end = follow(client, ns, lang, ns.debate_id, workspace, ns.from_seq, ended=ended,
                 out=sys.stdout)  # fmt: skip
    return end if isinstance(end, int) else 0


def event_line(event: dict, lang: str) -> str:
    """One event for a person: a failed speech by its outcome text (``speech_outcome.<CODE>``)."""
    payload = event["payload"]
    code = payload.get("code")
    text = tr(f"speech_outcome.{code}", lang) if code else payload.get("text") or ""
    return f"#{event['seq']} {event['type']} {text or payload.get('reason') or ''}".rstrip()


def _again(status: int) -> bool:
    """A call to make again: the API did not answer, asked to slow down, or failed on its side."""
    return status in (0, 429) or status >= 500


def _deadline(value: str) -> datetime:
    """A server's timestamp; one without a zone is in UTC, the store's."""
    parsed = datetime.fromisoformat(value)
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def _late(lang: str) -> int:
    """The turn's deadline passed before its answer was stored: said, and the exit code of a
    closed turn (ADENG-12)."""
    _say("cli.seat.late", lang)
    return exit_code("TURN_ALREADY_CLOSED", 409)


def _human_turn(
    client: Any,
    debate_id: str,
    seat_id: str,
    workspace: str | None,
    lang: str,
    as_json: bool = False,
    offered_until: str | None = None,
) -> int | None:
    """The caller's own human seat: the speech comes from the terminal, ended by an empty line.
    Each answer is made again while the API did not take it, until the turn's deadline (the
    offer's, then the turn's own), as ``seat`` sends a CLI's speech (B17). The first answer is
    always sent: this clock may be ahead of the API's, and the API alone knows whether the
    turn still takes it (ADFIX-9). A refusal is said as the CLI says one and is the exit code;
    so is a turn lost to its deadline (ADENG-12). None: the answer was stored, or no turn of
    the seat was open."""
    from .cli import _fail

    while True:
        status, turn = _call(client, "turns.next",
                             {"debate_id": debate_id, "seat_id": seat_id}, workspace)  # fmt: skip
        if not _again(status):
            break
        if offered_until and datetime.now(UTC) >= _deadline(offered_until):
            return _late(lang)
        time.sleep(RETRY_S)
    if status >= 400:
        return _fail(turn, status, as_json, lang)
    if status != 200:
        return None  # 204: no turn of this seat is open (taken already, or past its deadline)
    _say("cli.run.your_turn", lang, round=turn["round"], stage=turn["stage"], seat=turn["seat"])
    lines: list[str] = []
    for line in sys.stdin:
        if not line.strip():
            break
        lines.append(line.rstrip("\n"))
    fields = {"turn_id": turn["turn_id"], "turn_token": turn["turn_token"]}
    text = "\n".join(lines).strip()
    cap, answer = (
        ("turns.submit", {**fields, "text": text})
        if text
        else ("turns.decline", {**fields, "reason": "no text"})
    )
    deadline = _deadline(turn["deadline_at"])
    while True:
        status, body = _call(client, cap, answer, workspace)
        if status == 200:
            _say("cli.seat.submitted" if text else "cli.run.declined", lang)
            return None
        if not _again(status):
            return _fail(body, status, as_json, lang)
        if datetime.now(UTC) >= deadline:  # only a retry waits for the clock (ADFIX-9)
            return _late(lang)
        time.sleep(RETRY_S)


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


def seat(ns: argparse.Namespace, _parser: Any, lang: str) -> int:
    from ..providers.codex_provider import codex_enabled
    from ..runner.canary import REFUSED, read_canary, read_codex_canary, refusal
    from .cli import Client, _url

    codex = ns.provider == "codex"
    if codex and not codex_enabled():  # D6: the switch, read before anything is asked
        print(tr("cli.runner.codex_off", lang, prog="seat"), file=sys.stderr)
        return 2
    token = seat_token(ns, lang)
    if token is None:
        return 2
    # The read canary of the CLI the seat runs (E13; ruling F35 for Codex), refused as the runner
    # refuses: the report, then its own words under the seat's name, exit 1.
    verdict, lines = read_codex_canary() if codex else read_canary()
    if verdict != REFUSED:
        refusal(lines, "seat", ns.provider, lang)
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
            _speak(client, turn, workspace, lang, ns.provider)
            if ns.once:
                return 0
    except KeyboardInterrupt:
        return 0


def _speak(client: Any, turn: dict, workspace: str | None, lang: str, kind: str) -> None:
    from ..providers import create_provider

    _say("cli.seat.turn", lang, turn=turn["turn_id"], round=turn["round"], stage=turn["stage"])
    deadline = datetime.fromisoformat(turn["deadline_at"])
    left = int((deadline - datetime.now(UTC)).total_seconds())
    # The engine's own class for the kind (``PROVIDERS``, as ``create_provider_agent`` takes it):
    # a Codex turn gets the ``CodexProvider``'s read-only sandbox and scratch folder as a runner's
    # Codex debater does (wave M row M.4), and no model is named (ruling F4).
    provider = create_provider(
        kind, web_search=bool(turn["policy"].get("web_search")), timeout=max(10, left - 10)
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
        # The provider's own code where the outcome catalogue names one: both CLIs fail a call
        # that ran out of its time AGENT_TIMEOUT (ADENG-7). Any other failure is AGENT_FAILED;
        # the CLI's own sentence, which is untrusted, never reaches the reason the hub keeps.
        # A Claude Code timeout gets here only past the deadline below: its provider tries the
        # call once more, and two attempts of the room less ten seconds are past the turn (WS-4).
        code = result.error or ""
        fields["reason"] = code if f"speech_outcome.{code}" in catalogue("en") else "AGENT_FAILED"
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
