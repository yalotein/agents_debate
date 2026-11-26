"""Runner rules that need no services (rescue row 5.2; design 10 sections 1 and 5).

``serve --with-runner`` refuses a bind that is not loopback (B10) and gives its runner the
kinds ``--kinds`` names, none by default (I-074); the runner refuses Codex, which has no read
canary yet (D6, E13); a stored snapshot comes back as engine state with its
enums, so a resumed moderator sees the same state an unbroken run would.
"""

import json
import re
import socket
import subprocess
import sys
from pathlib import Path

import pytest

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


def test_the_runner_does_not_offer_codex():
    done = run_cli("runner", "--kinds", "claude_code,codex")
    assert done.returncode == 2
    assert "Codex" in done.stderr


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
