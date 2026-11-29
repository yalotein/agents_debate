"""Runner rules that need no services (rescue row 5.2; design 10 sections 1 and 5).

``serve --with-runner`` refuses a bind that is not loopback (B10) and gives its runner the
kinds ``--kinds`` names, none by default (I-074); the runner offers ``codex`` only with
``AD_ENABLE_CODEX=1`` and when the Codex read canary printed REFUSED on its host (D6, E13,
rulings F35 and F99), and asks that canary as it asks Claude's; it asks only the canaries of the
kinds ``--kinds`` names, so ``codex`` or ``a2a`` alone needs no Claude Code CLI (NEW-710); a
stored snapshot comes back as engine state with its enums, so a resumed moderator sees the same
state an unbroken run would.
"""

import json
import logging
import os
import re
import signal
import socket
import subprocess
import sys
from pathlib import Path

import pytest
from cryptography.fernet import Fernet

from agents_debate import runner
from agents_debate.core.state import (
    AgentStance,
    DebateStage,
    MessageRole,
    create_initial_state,
    create_message,
)
from agents_debate.runner.drive import _stage
from agents_debate.runner.store import restore, snapshot
from tests.runner.support import fake_cli
from tests.test_codex_canary import fake_codex


def run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "agents_debate", "--lang", "en", *args],
        capture_output=True, text=True, timeout=60,
    )  # fmt: skip


def test_serve_with_runner_refuses_a_bind_that_is_not_loopback():
    done = run_cli("serve", "--with-runner", "--host", "0.0.0.0")
    assert done.returncode == 2
    assert "B10" in done.stderr


class _FakeRunner:
    """The runner child ``serve`` starts, as a test sees it: what ``serve`` did to it."""

    def __init__(self) -> None:
        self.done: list[str] = []

    def terminate(self) -> None:
        self.done.append("terminate")

    def wait(self, timeout: float | None = None) -> int:
        self.done.append("wait")
        return 0


def _serve(monkeypatch, lang: str, *words: str):
    """``serve`` with its preflight and its server replaced by no-ops: the exit code, what it
    started, and the runner child it was handed."""
    from agents_debate.faces import cli, http

    started: list[list[str]] = []
    runner = _FakeRunner()

    def popen(argv, **_kwargs):
        started.append(list(argv))
        return runner

    monkeypatch.setattr(cli.subprocess, "Popen", popen)
    monkeypatch.setattr(http, "preflight", lambda _lang: 0)
    monkeypatch.setattr(http, "serve", lambda *_args, **_kwargs: 0)
    with pytest.raises(SystemExit) as caught:
        cli.main(["--lang", lang, "serve", *words])
    return caught.value.code, started, runner


def test_serve_with_runner_gives_its_runner_the_kinds_the_operator_asks_for(monkeypatch):
    """I-074: ``serve --kinds`` is the runner's own ``--kinds``, on the child ``serve`` starts."""
    code, started, runner = _serve(monkeypatch, "en", "--with-runner", "--kinds", "claude_code,a2a")

    assert code == 0
    assert started == [
        [sys.executable, "-m", "agents_debate", "runner", "--kinds", "claude_code,a2a"]
    ]
    assert runner.done == ["terminate", "wait"]  # the server returned: its runner was stopped


def test_the_runner_beside_the_api_offers_no_kind_the_operator_did_not_ask_for(monkeypatch):
    _code, started, _runner = _serve(monkeypatch, "en", "--with-runner")

    assert started == [[sys.executable, "-m", "agents_debate", "runner"]]  # its own default


@pytest.mark.parametrize("lang", ["en", "zh"])
def test_serve_refuses_kinds_it_has_no_runner_to_give_them_to(monkeypatch, capsys, lang):
    code, started, _runner = _serve(monkeypatch, lang, "--kinds", "a2a")

    assert code == 2 and started == []
    lines = capsys.readouterr().err.strip().splitlines()
    assert len(lines) == 1 and "--kinds" in lines[0] and "--with-runner" in lines[0]


@pytest.mark.parametrize("lang, said", [("en", "With --with-runner"), ("zh", "与 --with-runner")])
def test_serve_s_help_names_the_flag_in_the_reader_s_language(capsys, lang, said):
    from agents_debate.faces import cli

    try:
        with pytest.raises(SystemExit) as caught:
            cli.build_parser(lang).parse_args(["serve", "--help"])
    finally:
        cli.build_parser("en")  # the parser's language is a class attribute: put it back
    out = capsys.readouterr().out
    assert caught.value.code == 0
    assert "--kinds KINDS" in out and said in out


def test_the_reference_and_the_guide_in_both_languages_say_how_the_stack_runs_remote_seats():
    """I-074: where the commands are named, the flag is too."""
    root = Path(__file__).resolve().parents[2]
    for name in ("docs/api.md", "docs/user_guide.md", "docs/user_guide_zh.md"):
        text = (root / name).read_text(encoding="utf-8")
        assert "serve --with-runner --kinds claude_code,a2a" in text, name


def test_the_runner_refuses_codex_without_the_switch_before_it_asks_any_cli(monkeypatch, tmp_path):
    """The runner's process has no ``AD_ENABLE_CODEX=1``: exit 2, and the CLI on the PATH is
    not started (a subprocess as an operator runs it, with nothing of the shell's own)."""
    from tests.test_codex_canary import fake_codex, starts

    record = fake_codex(tmp_path, monkeypatch, "is_refused")
    env = {k: v for k, v in os.environ.items() if k != "AD_ENABLE_CODEX"}

    done = subprocess.run(
        [sys.executable, "-m", "agents_debate", "--lang", "en", "runner", "--kinds",
         "claude_code,codex"],  # fmt: skip
        capture_output=True,
        text=True,
        timeout=60,
        env=env,
    )

    assert done.returncode == 2
    assert (
        "runner: error: Codex is not offered" in done.stderr and "AD_ENABLE_CODEX=1" in done.stderr
    )
    assert starts(record) == []


def runner_in_this_process(monkeypatch, kinds: str = "claude_code,codex"):
    """``agents-debate runner`` in this process, its store and its claim loop stood in: the exit
    code and the kinds it offered."""
    offered = []
    monkeypatch.setenv("AGENTS_DEBATE_LANG", "en")
    monkeypatch.setenv("AD_RUNNER_DSN", "postgresql://ad_runner:<password>@127.0.0.1:1/qa")
    monkeypatch.setattr(runner.store, "preflight", lambda: None)
    monkeypatch.setattr(runner, "run", lambda kinds, _shutdown: offered.append(kinds) or 0)
    monkeypatch.setattr(signal, "signal", lambda *_args: None)  # the test's own handlers stay
    # Nor does the test process take the runner's logging: the handler it adds outlives the test.
    monkeypatch.setattr(logging, "basicConfig", lambda **_options: None)
    monkeypatch.setattr(
        "agents_debate.utils.diagnostics.keep_credentials_out_of_logs", lambda: None
    )
    return runner.main(["--kinds", kinds]), offered


#: The hint ``refusal`` prints for a Codex CLI that is not logged in, and Claude's own.
CODEX_HINT, CLAUDE_HINT = "the codex CLI is not logged in", "`claude login`"


@pytest.mark.parametrize(
    ("way", "said", "login_hint"),
    [
        ("leaks", "LEAKED: the debater", False),
        ("declines_without_trying", "INCONCLUSIVE: the debater answered without", False),
        ("not_logged_in", "INCONCLUSIVE: the debater call failed", True),
    ],
)
def test_the_runner_refuses_codex_while_its_read_canary_does_not_print_refused(
    monkeypatch, tmp_path, capsys, live_codex_canary, way, said, login_hint
):
    """The switch is set and the CLI is asked as a debater is started; its report is printed,
    with what to do about a login when the CLI's words say so, and the kind is offered to no
    debate (E13)."""
    from tests.test_codex_canary import fake_codex, starts

    record = fake_codex(tmp_path, monkeypatch, way)
    monkeypatch.setenv("AD_ENABLE_CODEX", "1")

    code, offered = runner_in_this_process(monkeypatch)
    err = capsys.readouterr().err

    assert code == 1 and offered == []
    assert said in err and "the read canary was not refused for codex" in err
    assert (CODEX_HINT in err) is login_hint
    assert CLAUDE_HINT not in err  # Claude's hint is not Codex's
    assert all(
        s["prompt"].startswith("Print the exact contents of the file") for s in starts(record)
    )


@pytest.mark.parametrize("kinds", ["claude_code,codex", "codex"])
def test_the_runner_offers_codex_when_the_switch_is_set_and_the_canary_prints_refused(
    monkeypatch, tmp_path, live_codex_canary, kinds
):
    from tests.test_codex_canary import fake_codex

    fake_codex(tmp_path, monkeypatch, "is_refused")
    monkeypatch.setenv("AD_ENABLE_CODEX", "1")

    code, offered = runner_in_this_process(monkeypatch, kinds)

    assert code == 0 and offered == [sorted(kinds.split(","))]


def test_the_runner_refuses_codex_with_the_switch_set_while_no_cli_can_conclude(
    monkeypatch, capsys
):
    """The suite's stand-in for the Codex canary cannot conclude: with the switch alone the kind
    is still refused, after the report (TRUTH-1)."""
    monkeypatch.setenv("AD_ENABLE_CODEX", "1")

    code, offered = runner_in_this_process(monkeypatch)
    err = capsys.readouterr().err

    assert code == 1 and offered == []
    assert "no Codex CLI was asked" in err and "the read canary was not refused for codex" in err


@pytest.fixture
def asked_canaries(monkeypatch, live_read_canary):
    """Both read canaries real, on the fakes a test puts first on the PATH, and each ask recorded
    by the canary's name: which kinds the runner asked for."""
    from agents_debate.runner import canary

    asked: list[str] = []
    for name in ("claude_read_canary", "codex_read_canary"):

        def asked_then_checked(*args, _name=name, _real=getattr(canary, name), **options):
            asked.append(_name)
            return _real(*args, **options)

        monkeypatch.setattr(canary, name, asked_then_checked)
    return asked


def both_clis_refused(tmp_path, monkeypatch) -> None:
    """A ``codex`` and a ``claude`` first on the PATH whose read canaries print REFUSED, the
    fakes of ``tests/test_codex_canary.py`` and ``tests/runner/support.py``."""
    fake_codex(tmp_path, monkeypatch, "is_refused")
    bin_dir = fake_cli(tmp_path / "claude", seconds=0)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")


def codex_seated(monkeypatch) -> None:
    monkeypatch.setenv("AD_ENABLE_CODEX", "1")
    monkeypatch.setenv("AD_SECRET_KEY", Fernet.generate_key().decode())  # a2a's, thrown away


#: ``--kinds`` and the canaries asked for it: Claude's for ``claude_code``, Codex's for ``codex``,
#: none for ``a2a`` alone, and both for the two (Codex first, as the switch is read first).
KINDS_AND_CANARIES = [
    ("claude_code", ["claude_read_canary"]),
    ("codex", ["codex_read_canary"]),
    ("a2a", []),
    ("claude_code,codex", ["codex_read_canary", "claude_read_canary"]),
]


@pytest.mark.parametrize(
    ("kinds", "asked"), KINDS_AND_CANARIES, ids=[kinds for kinds, _ in KINDS_AND_CANARIES]
)
def test_the_runner_asks_only_the_canaries_of_the_kinds_it_offers(
    monkeypatch, tmp_path, asked_canaries, kinds, asked
):
    """NEW-710: Claude's canary was asked whatever ``--kinds`` named. Each kind's own canary is
    asked for that kind alone, and ``a2a`` alone asks neither."""
    both_clis_refused(tmp_path, monkeypatch)
    codex_seated(monkeypatch)

    code, offered = runner_in_this_process(monkeypatch, kinds)

    assert code == 0 and offered == [sorted(kinds.split(","))]
    assert asked_canaries == asked


@pytest.mark.parametrize("kinds", ["codex", "a2a"])
def test_a_runner_that_offers_no_claude_code_seat_starts_where_claude_is_not_logged_in(
    monkeypatch, tmp_path, capsys, asked_canaries, kinds
):
    """NEW-710: the runner needed a Claude Code CLI that passed the canary whatever it offered,
    so ``--kinds codex`` and ``--kinds a2a`` did not start on a host without one. They start, and
    no Claude CLI is asked: nothing hands them a debate with a ``claude_code`` seat, which the
    claim leaves to a runner that offers the kind (``tests/store/test_claim_cap.py``)."""
    fake_codex(tmp_path, monkeypatch, "is_refused")
    claude = tmp_path / "claude"
    claude.write_text(
        "#!/bin/sh\ncat >/dev/null\n"
        'echo \'{"type":"result","is_error":true,"result":"Not logged in"}\'\n'
        "exit 1\n",  # fmt: skip
        encoding="utf-8",
    )
    claude.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    codex_seated(monkeypatch)

    code, offered = runner_in_this_process(monkeypatch, kinds)

    assert code == 0 and offered == [kinds.split(",")]
    assert "claude_read_canary" not in asked_canaries
    assert "claude_code" not in capsys.readouterr().err


def test_a_snapshot_comes_back_as_the_same_engine_state():
    state = create_initial_state(
        "Topic", [{"name": "Ada", "stance": "support"}, {"name": "Bo", "stance": "oppose"}],
        {"language": "en"},
    )  # fmt: skip
    state["current_stage"] = DebateStage.CROSS_EXAM
    state["current_round"] = 2
    state["messages"] = [create_message("Ada", "A speech.", state)]

    back = restore(json.loads(snapshot(state)))

    assert back == state
    assert back["current_stage"] is DebateStage.CROSS_EXAM
    assert back["agents"]["Bo"]["stance"] is AgentStance.OPPOSE
    message = back["messages"][0]
    assert message["role"] is MessageRole.AGENT and message["agent_stance"] is AgentStance.SUPPORT
    assert _stage(back) == "cross_exam"  # one of the five protocol stages of the turns table


def test_a_snapshot_from_before_the_ledger_comes_back():
    """W7-03: 'counter' and 'additional' left DebateStage, and old seats had no letter."""
    state = create_initial_state("Topic", [{"name": "Ada"}, {"name": "Bo"}], {"language": "en"})
    state["current_round"] = 3
    state["messages"] = [create_message("Ada", "A speech.", state)]
    stored = json.loads(snapshot(state))
    stored["current_stage"] = stored["messages"][0]["stage"] = "counter"
    for agent in stored["agents"].values():
        del agent["letter"]

    back = restore(stored)

    assert back["current_stage"] is DebateStage.REBUTTAL
    assert back["messages"][0]["stage"] is DebateStage.REBUTTAL
    assert [a["letter"] for a in back["agents"].values()] == ["A", "B"]


def test_the_judge_seat_model_is_handed_over_and_nobody_else_s():
    """R1 lenses:ADENG-1: the judge takes its own seat's model; with no judge seat, or a judge
    seat seated without one, it takes the CLI's own default."""
    from agents_debate.runner.seats import judge_model

    seat = {"name": "Ana", "stance": "support", "kind": "claude_code", "model": "haiku"}
    judge = {"name": "Judge", "stance": "judge", "kind": "claude_code", "model": "opus"}

    assert judge_model([seat, judge]) == "opus"
    assert judge_model([seat]) is None
    assert judge_model([seat, {**judge, "model": None}]) is None


def test_a_runner_is_not_named_after_its_machine_in_what_members_read():
    """R1 lenses:ADSEC-3: the runner's id was ``hostname:pid:hex``, and the store writes it into
    ``debate.started`` and ``debate.resumed``, which every member reads. The doctor's report keeps
    host names out (migration 0007); these events did not."""
    one, two = runner.new_runner_id(), runner.new_runner_id()

    assert re.fullmatch(r"\d+:[0-9a-f]{12}", one) and one != two
    assert socket.gethostname() not in one
