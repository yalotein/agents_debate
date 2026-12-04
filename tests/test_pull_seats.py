"""Pull seats without services (rescue row 5.5; design 11 sections 2 and 9.3, ruling B5).

``agents-debate seat`` takes a seat token only, from stdin, a file nobody else may read, or
``AGENTS_DEBATE_SEAT_TOKEN``, and refuses a member's key before it calls anything; with
``--provider codex`` and no ``AD_ENABLE_CODEX=1`` it refuses before any CLI is asked (the seat on
Codex is ``tests/test_seat_codex.py``). A
``connected`` seat names its agent in the fourth ``--seat`` part. The engine seats connected and
human seats on ``OfferedProvider``, which fails when no runner bound it, and builds no judge
when nothing runs a CLI (ruling F20), and marks a human seat human in the engine state, so the
judge keeps a verdict that may quote a person out of memory. An agent name may not look like an
agent id. Without a store a seat token opens nothing. The same rules
with a store and a runner: ``tests/integration/test_connected_seats.py``.

What code the seat declines a failed turn with (design 11 line 391; I-100, NEW-733): the
provider's own where the outcome catalogue names one, ``AGENT_TIMEOUT`` for a call that ran out
of its time on either CLI, and ``AGENT_FAILED`` for any other failure.
"""

import os
import subprocess
import sys
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from agents_debate.core.config import AgentConfig, DebateConfig
from agents_debate.core.state import create_initial_state
from agents_debate.engine.graph import DebateGraph
from agents_debate.faces.cli import _seat, build_parser
from agents_debate.faces.http import create_app
from agents_debate.i18n import tr
from agents_debate.identity import Platform
from agents_debate.providers import codex_provider, process
from agents_debate.providers.offered import OfferedProvider
from agents_debate.providers.process import TIMEOUT_ERROR, cli_said
from agents_debate.service.agents import AgentRequest
from agents_debate.service.debates import Seat
from agents_debate.service.registry import CAPS

#: A connected seat's turn as ``turns.next`` gives it (``Offered``, ``service/turns.py``).
TURN_ID = "3f0a2c41-0000-4000-8000-000000000001"
TURN = {
    "turn_id": TURN_ID, "debate_id": "d1", "seat_id": "s1", "seat": "Ben", "kind": "connected",
    "round": 1, "stage": "opening", "instruction": "You are seat A. [untrusted: the topic]",
    "system_prompt": "You are a debater. [untrusted: the seat's persona]",
    "policy": {"web_search": True}, "obligations": [], "turn_token": "turn-token-throwaway",
    "deadline_at": (datetime.now(UTC) + timedelta(seconds=300)).isoformat(),
}  # fmt: skip


def seat_cli(*args: str, stdin: str = "", **env: str) -> subprocess.CompletedProcess:
    clean = {k: v for k, v in os.environ.items() if k != "AGENTS_DEBATE_SEAT_TOKEN"}
    return subprocess.run(
        [sys.executable, "-m", "agents_debate", "--lang", "en", "seat", "--agent", "box", *args],
        input=stdin, capture_output=True, text=True, timeout=60, env={**clean, **env},
    )  # fmt: skip


def test_seat_refuses_a_members_key_a_readable_file_and_codex(tmp_path):
    key = seat_cli(AGENTS_MEMORY_API_KEY="sk_am_member", AGENTS_DEBATE_SEAT_TOKEN="sk_am_member")
    assert key.returncode == 2 and "sk_ad_seat_" in key.stderr
    assert seat_cli("--seat-token-stdin", stdin="ams_session\n").returncode == 2
    loose = tmp_path / "token"
    loose.write_text("sk_ad_seat_abc\n")
    loose.chmod(0o644)
    done = seat_cli("--seat-token-file", str(loose))
    assert done.returncode == 2 and "mode 600" in done.stderr
    codex = seat_cli("--provider", "codex", AGENTS_DEBATE_SEAT_TOKEN="sk_ad_seat_abc")
    assert codex.returncode == 2 and "Codex" in codex.stderr


def test_run_and_seat_are_in_the_tree_and_a_connected_seat_names_its_agent():
    parser = build_parser()
    ns = parser.parse_args(["run", "Topic", "--seat", "A:support:claude_code:haiku",
                            "--seat", "B:oppose:connected:ben-laptop", "--timeout", "5"])  # fmt: skip
    assert ns.op == "run" and ns.timeout == 5
    assert [_seat(s, parser) for s in ns.seats] == [
        {"name": "A", "stance": "support", "kind": "claude_code", "model": "haiku"},
        {"name": "B", "stance": "oppose", "kind": "connected", "agent": "ben-laptop"},
    ]
    assert parser.parse_args(["seat", "--agent", "x", "--once"]).op == "seat"


@pytest.mark.parametrize(
    "seat",
    [
        {"name": "B", "stance": "oppose", "kind": "connected"},  # no agent
        {"name": "B", "stance": "oppose", "kind": "human", "agent": "x"},
        {"name": "J", "stance": "judge", "kind": "connected", "agent": "x"},
    ],
)
def test_a_seat_names_an_agent_only_when_connected_and_the_judge_runs_a_cli(seat):
    first = {"name": "A", "stance": "support", "kind": "claude_code"}
    from agents_debate.service.debates import DebateFields

    with pytest.raises(ValidationError):
        DebateFields(topic="t", seats=[Seat(**first), Seat(**seat)])


def test_offered_seats_run_on_offered_provider_and_no_judge_without_a_cli():
    config = DebateConfig(
        topic="t",
        agents=[AgentConfig(name="A", stance="support", provider="connected"),
                AgentConfig(name="B", stance="oppose", provider="human")],
    )  # fmt: skip
    engine = DebateGraph()
    engine.setup(config)
    providers = [agent.provider for agent in engine.agents.values()]
    assert [type(p) for p in providers] == [OfferedProvider, OfferedProvider]
    assert engine.judge_provider is None  # nothing runs a CLI: JUDGE_ABSENT (ruling F20)
    unbound = providers[0].call_agent("speak")
    assert not unbound.success and unbound.error == "AGENT_OFFLINE"
    assert providers[0].supports_web_research() and not providers[1].supports_web_research()


def test_a_seat_token_is_refused_before_parsing_on_every_other_route(monkeypatch):
    monkeypatch.delenv("AD_DSN", raising=False)
    api = TestClient(create_app(Platform("http://127.0.0.1:9")))
    headers = {"Authorization": f"Bearer sk_ad_seat_{uuid.uuid4().hex}"}
    stream = api.get(f"/ad/v1/w/me/debates/{uuid.uuid4()}/events/stream", headers=headers)
    assert stream.status_code == 401
    for cap in CAPS:
        if cap.http is None or cap.id.startswith("turns."):
            continue
        method, path = cap.http
        for name in ("ws", "debate_id", "seat_id", "turn_id", "token_id"):
            path = path.replace(f"{{{name}}}", str(uuid.uuid4()))
        path = path.replace("{agent_id}", "a").replace("{user_id}", "u")
        path = path.replace("{invite_id}", "i").replace("{key_id}", "k")
        answer = api.request(method, path, json={} if method != "GET" else None, headers=headers)
        assert (answer.status_code, answer.json()["error"]["code"]) == (401, "UNAUTHORIZED"), cap.id


def test_an_agent_name_may_not_look_like_an_agent_id():
    with pytest.raises(ValidationError):  # it could stand for another agent in an id lookup
        AgentRequest(name=str(uuid.uuid4()))
    with pytest.raises(ValidationError):
        AgentRequest(name=uuid.uuid4().hex)
    assert AgentRequest(name="a-box").name == "a-box"


def test_an_agent_name_is_safe_to_paste_into_a_terminal():
    for name in ("x\x1b[201~;id", "a\x0fb", "a\x9bb", "a\u202eb", "--once"):
        with pytest.raises(
            ValidationError
        ):  # a terminal escape, a C1 CSI, a bidi override, an option
            AgentRequest(name=name)
    assert AgentRequest(name="lin-laptop.2").name == "lin-laptop.2"


def test_a_human_seat_is_human_in_the_engine_state():
    seats = [AgentConfig(name="A", stance="support", provider="claude_code"),
             AgentConfig(name="B", stance="oppose", provider="human")]  # fmt: skip
    state = create_initial_state("t", [seat.model_dump() for seat in seats], {"language": "en"})
    assert [state["agents"][n]["is_human"] for n in ("A", "B")] == [False, True]


def test_a_followed_failed_speech_reads_as_its_outcome_in_the_readers_language():
    """F8, F19: run (and watch) show a speech's outcome code in the catalogue's words."""
    from agents_debate.faces.compose import event_line
    from agents_debate.i18n import tr

    failed = {"seq": 7, "type": "speech.failed", "payload": {"code": "STOPPED"}}
    for lang in ("en", "zh"):
        assert event_line(failed, lang) == f"#7 speech.failed {tr('speech_outcome.STOPPED', lang)}"
    ended = {"seq": 8, "type": "debate.completed", "payload": {"reason": "stopped_by_host"}}
    assert event_line(ended, "en") == "#8 debate.completed stopped_by_host"


def test_seat_names_itself_in_a_refusal():
    """NEW-171: seat shares the runner's refusal texts, but not its name."""
    codex = seat_cli("--provider", "codex", AGENTS_DEBATE_SEAT_TOKEN="sk_ad_seat_abc")
    assert codex.stderr.startswith("seat: error: Codex is not offered")


def test_seat_says_how_to_log_in_when_the_cli_is_not(tmp_path):
    """NEW-170: a CLI that is not logged in is told what to do, with the CLI's own words (one
    quoted line) in the canary's report."""
    fake = tmp_path / "claude"
    fake.write_text(
        "#!/bin/sh\ncat >/dev/null\n"
        'echo \'{"type":"result","is_error":true,"result":"Not logged in \\u00b7 Please run /login"}\'\n'
        "exit 1\n"
    )
    fake.chmod(0o755)
    out = seat_cli(AGENTS_DEBATE_SEAT_TOKEN="sk_ad_seat_abc",
                   PATH=f"{tmp_path}:{os.environ['PATH']}")  # fmt: skip
    assert out.returncode == 1
    assert 'exited with status 1; it said "Not logged in · Please run /login"' in out.stderr
    assert "seat: error: the read canary was not refused for claude_code" in out.stderr
    assert "runner: error" not in out.stderr
    for what in ('--setting-sources ""', "`claude login`", "CLAUDE_CODE_OAUTH_TOKEN",
                 "`claude setup-token`", "ANTHROPIC_AUTH_TOKEN", "F18"):  # fmt: skip
        assert what in out.stderr, what


def test_a_followed_speech_keeps_its_paragraphs_but_no_control_character(capsys):
    """NEW-172: newline and tab stay real; ESC, BEL, CR and other C0/C1 controls do not."""
    import argparse

    from agents_debate.faces.compose import follow

    text = "First.\n\nSecond\tpart.\x1b[2J\x07\r\x00\x85\u202eEnd"
    page = {"items": [{"seq": 1, "type": "speech.accepted", "payload": {"text": text}},
                      {"seq": 2, "type": "debate.completed", "payload": {"status": "completed"}}],
            "last_seq": 2}  # fmt: skip

    class Client:
        def call(self, *_args):
            return 200, page

    end = follow(Client(), argparse.Namespace(json=False), "en", "d1", None, ended=True)
    shown = capsys.readouterr().err
    assert end == "completed"
    lines = shown.splitlines()
    assert lines[:2] == ["#1 speech.accepted First.", ""]
    assert lines[2] == "Second\tpart.\ufffd[2J" + "\ufffd" * 5 + "End"
    assert not any(c in shown for c in "\x1b\x07\r\x00\x85\u202e")


def test_a_listed_title_with_line_breaks_stays_on_its_row(capsys):
    from agents_debate.faces.cli import _table

    _table(["id", "title"], [["d1", "First line\nsecond\tline"], ["d2", "ok"]])
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 3 and "First line second line" in lines[1]


class Declines:
    """The API as ``_speak`` calls it: each call is recorded as ``(capability, fields)``."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []

    def call(self, cap, fields: dict, _workspace):
        self.calls.append((cap.id, fields))
        return 200, {"turn_id": fields["turn_id"], "status": "submitted"}


def child_answering(monkeypatch, answer: str) -> None:
    """No CLI child runs: ``CliProcess.run`` answers ``answer`` with the report the real one
    writes for it (``providers/process.py``), and each provider makes of it what it does for a
    debater (``tests/test_cli_process.py`` holds those reports to the same two outcomes)."""

    def run(self, cmd, text, cwd, timeout):
        if answer == "ran out of its time":
            return None, f"{TIMEOUT_ERROR} (exceeded {timeout} seconds)"
        if answer == "exited 1, not logged in":
            return None, f"{self.label} exited with status 1; it said {cli_said(NOT_LOGGED_IN)}"
        return "", None  # a clean exit that printed no result event

    monkeypatch.setattr(process.CliProcess, "run", run)


NOT_LOGGED_IN = "Not logged in \u00b7 Please run /login"


@pytest.mark.parametrize("kind", ["claude_code", "codex"])
@pytest.mark.parametrize(
    ("answer", "reason"),
    [
        ("ran out of its time", "AGENT_TIMEOUT"),
        ("exited 1, not logged in", "AGENT_FAILED"),
        ("no final result", "AGENT_FAILED"),
    ],
)
def test_the_seat_declines_a_failed_turn_with_the_code_the_cli_failure_is(
    monkeypatch, kind, answer, reason
):
    """Design 11 line 391: "on a local CLI failure: turns.decline with the error code" (I-100,
    NEW-733). The seat declined every failure ``AGENT_FAILED``, where both providers fail a call
    that ran out of its time ``AGENT_TIMEOUT``. The seat now sends the provider's code where the
    outcome catalogue names one, and ``AGENT_FAILED`` for any other failure, whose sentence
    never reaches the reason: the CLI's words are untrusted, and the hub keeps the reason. The
    child is stood in to answer at once; what a whole timeout costs a Claude Code seat is the
    next test's."""
    monkeypatch.setenv("AD_ENABLE_CODEX", "1")  # the Codex call path alone: no canary is asked
    monkeypatch.setattr(
        codex_provider, "codex_read_canary_refused", lambda codex_path="codex": True
    )
    child_answering(monkeypatch, answer)
    from agents_debate.faces.compose import _speak

    api = Declines()
    _speak(api, dict(TURN), None, "en", kind)

    fields = {"turn_id": TURN_ID, "turn_token": "turn-token-throwaway", "reason": reason}
    assert api.calls == [("turns.decline", fields)]


@pytest.mark.parametrize(
    ("kind", "attempted", "calls", "said"),
    [
        ("claude_code", 2, [], "cli.seat.late"),  # tried once more; the deadline passes first
        ("codex", 1, [("turns.decline", "AGENT_TIMEOUT")], "cli.seat.declined"),
    ],
)
def test_a_cli_that_ran_out_of_its_time_claude_code_s_seat_reaches_the_deadline_first(
    monkeypatch, capsys, kind, attempted, calls, said
):
    """WS-4 (ruling F108 (iii), dated): the seat gives the CLI the room less ten seconds, and the
    Claude provider tries a timed-out call once more (`_run_cli_with_retry`), so on a Claude Code
    seat the return always comes after the turn's deadline: two attempts and a back-off against
    the room (here 2 x 290 s and 0.25 s on a turn with 300 s left). No decline is sent, the seat
    prints `cli.seat.late`, and the hub's own deadline ends the turn `AGENT_TIMEOUT`. The Codex
    provider tries once, so its seat declines in time with the provider's code. Each attempt here
    takes its whole timeout on a clock the test turns: no time is waited. The turn is 300 seconds
    so that a seat giving the CLI half the room per attempt would decline in time here (2 x 145 s
    and 0.25 s): on a shorter turn ten seconds is each attempt's floor, and it would not."""
    from agents_debate.faces import compose
    from agents_debate.providers import claude_code_provider

    began = datetime.fromisoformat(TURN["deadline_at"]) - timedelta(seconds=300)
    clock = [began]

    class Turned(datetime):
        """The seat's clock, as ``compose`` reads it."""

        @classmethod
        def now(cls, tz=None):
            return clock[0]

    def run(self, cmd, text, cwd, timeout):
        clock[0] += timedelta(seconds=timeout)  # the CLI used its whole timeout
        return None, f"{TIMEOUT_ERROR} (exceeded {timeout} seconds)"

    monkeypatch.setenv("AD_ENABLE_CODEX", "1")
    monkeypatch.setattr(
        codex_provider, "codex_read_canary_refused", lambda codex_path="codex": True
    )
    monkeypatch.setattr(compose, "datetime", Turned)
    monkeypatch.setattr(process.CliProcess, "run", run)
    backoff = []
    monkeypatch.setattr(
        claude_code_provider, "_claude_retry_backoff",
        lambda attempt: (backoff.append(attempt), clock.__setitem__(0, clock[0] + timedelta(seconds=0.25))),
    )  # fmt: skip
    api = Declines()
    compose._speak(api, dict(TURN), None, "en", kind)
    said_on = capsys.readouterr().err  # ``_say`` prints to stderr

    assert backoff == (
        [0] if attempted == 2 else []
    )  # tried once more on Claude Code, once on Codex
    assert api.calls == [
        (cap, {"turn_id": TURN_ID, "turn_token": "turn-token-throwaway", "reason": reason})
        for cap, reason in calls
    ]  # fmt: skip
    assert tr(said, "en") in said_on, said_on
    if kind == "claude_code":
        assert tr("cli.seat.declined", "en") not in said_on
        # For every room the two attempts are past the deadline: 2 x max(10, left - 10) + 0.25.
        assert all(2 * max(10, left - 10) + 0.25 > left for left in range(1, 900))
