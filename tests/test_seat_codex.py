"""``agents-debate seat --provider codex``: a connected seat's turn on the Codex CLI (wave M row
M.4; I-093, NEW-709; rulings F35, F98 and F99).

The command refused ``--provider codex`` and ran every connected seat's turn on the Claude Code
CLI, where design 20 line 282 lists both. It offers the kind as the runner does, in its own
process: without ``AD_ENABLE_CODEX=1`` it exits 2 with the runner's words, and while the Codex
read canary of that process prints other than REFUSED it exits 1 with the canary's report (a CLI
that is not logged in cannot conclude). A turn then runs through the engine's own provider for the
kind (``create_provider``: the ``CodexProvider``, its read-only sandbox, its scratch folder and its
one timeout), and the turn's instruction and system prompt reach it as the engine hands them to a
debater. The fake ``codex`` is the canary tests' (``tests/test_codex_canary.py``), first on the
PATH, and records how it was started; a ``claude`` on the PATH records that it was started, and
never is.

The service's half needs no change: a connected seat is one kind, ``connected``, whatever CLI its
holder runs (``Kind`` in ``agents_debate/service/debate_schema.py``; a registered agent is
``connected`` or ``a2a``, ``AgentRequest`` in ``service/agents.py``), so the service has no
refusal of a Codex connected seat for the command to widen: the command's gate is the only one on
the CLI.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from agents_debate.i18n import catalogue, tr
from agents_debate.providers import process
from agents_debate.providers.codex_provider import CodexProvider
from tests.test_codex_canary import DEBATER_LINE, fake_codex, shape_of, starts

ROOT = Path(__file__).resolve().parents[1]
#: A seat token of the right shape and no value (B5): the API is stood in, nothing is called.
TOKEN = "sk_ad_seat_throwaway"
TURN_ID = "3f0a2c41-0000-4000-8000-000000000001"
#: A connected seat's turn is offered for this long (``OFFER_SECONDS``, ``agents_debate/runner/seats.py``).
OFFERED_FOR = 300
INSTRUCTION = "You are seat A. [untrusted: the topic, other seats' speeches]"
SYSTEM = "You are a debater. [untrusted: the seat's persona]"
#: Every key the command asks for. ``cli.seat.codex_off`` is not among them: its words (the
#: command ran a turn on the Claude Code CLI alone) were what this row made untrue.
SEAT_KEYS = (
    "cli.cmd.seat", "cli.flag.agent", "cli.flag.seat_provider", "cli.flag.once",
    "cli.flag.token_stdin", "cli.flag.token_file", "cli.error.unreadable", "cli.seat.no_token",
    "cli.seat.file_mode", "cli.seat.waiting", "cli.seat.turn", "cli.seat.submitted",
    "cli.seat.declined", "cli.seat.late", "cli.runner.canary_failed", "cli.runner.codex_off",
    "cli.runner.codex_not_logged_in", "cli.runner.not_logged_in",
)  # fmt: skip
MODEL = re.compile(r"\b(gpt|haiku|sonnet|opus)\w*", re.I)


def offered(web_search: bool = True) -> dict:
    """A connected seat's turn as ``turns.next`` gives it (``Offered``, ``service/turns.py``). Its
    policy carries the debate's search switch alone (``offer``, ``runner/seats.py``): no model."""
    return {
        "turn_id": TURN_ID, "debate_id": "d1", "seat_id": "s1", "seat": "Ben", "kind": "connected",
        "round": 1, "stage": "opening", "instruction": INSTRUCTION, "system_prompt": SYSTEM,
        "policy": {"web_search": web_search}, "obligations": [],
        "deadline_at": (datetime.now(UTC) + timedelta(seconds=OFFERED_FOR)).isoformat(),
        "turn_token": "turn-token-throwaway",
    }  # fmt: skip


class Api:
    """The API as ``seat`` calls it: ``turns.next`` gives ``turn`` once and then says none is
    open; each call is recorded as ``(capability, fields)``."""

    def __init__(self, turn: dict | None) -> None:
        self.turn, self.calls, self.credentials = turn, [], []

    def client(self, _url: str, token: str | None, _lang: str) -> "Api":
        self.credentials.append(token)
        return self

    def call(self, cap, fields: dict, _workspace):
        self.calls.append((cap.id, fields))
        if cap.id == "turns.next":
            turn, self.turn = self.turn, None
            return (200, turn) if turn is not None else (204, None)
        assert cap.id in ("turns.submit", "turns.decline"), cap.id
        return 200, {"turn_id": fields["turn_id"], "status": "submitted"}


class NoApi:
    """What a seat that must refuse finds if it reaches the API."""

    def client(self, *_args) -> None:
        raise AssertionError("the seat reached the API before its canary printed REFUSED")


def seat_in_this_process(monkeypatch, api, lang: str = "en", *flags: str) -> int:
    """``agents-debate seat --agent box --provider codex`` in this process, its API stood in."""
    from agents_debate.faces import cli, compose

    monkeypatch.setattr(cli, "Client", api.client)
    monkeypatch.setenv("AGENTS_DEBATE_SEAT_TOKEN", TOKEN)
    try:
        parser = cli.build_parser(lang)
        words = ["seat", "--agent", "box", "--provider", "codex", *flags]
        return compose.seat(parser.parse_args(words), parser, lang)
    finally:
        cli.build_parser("en")  # the parser's language is a class attribute: put it back


def seat_cli(lang: str, **variables: str) -> subprocess.CompletedProcess:
    """The command as an operator runs it: a subprocess with nothing of this shell's ``AGENTS_*``
    variables and switch, and the variables given."""
    clean = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith("AGENTS_") and key != "AD_ENABLE_CODEX"
    }
    return subprocess.run(
        [sys.executable, "-m", "agents_debate", "--lang", lang, "seat", "--agent", "box",
         "--provider", "codex"],  # fmt: skip
        input="",
        capture_output=True,
        text=True,
        timeout=120,
        cwd=ROOT,
        env={**clean, **variables},
    )


def no_claude_on_path(tmp_path, monkeypatch) -> Path:
    """A ``claude`` first on the PATH that only records that it was started: the file it makes."""
    folder = tmp_path / "no-claude"
    folder.mkdir()
    marker = tmp_path / "claude-was-started"
    cli = folder / "claude"
    cli.write_text(f"#!/bin/sh\ntouch '{marker}'\ncat >/dev/null\nexit 1\n", encoding="utf-8")
    cli.chmod(0o755)
    monkeypatch.setenv("PATH", f"{folder}{os.pathsep}{os.environ['PATH']}")
    return marker


def provider_calls(monkeypatch) -> list[tuple[str, str, str | None, str | None]]:
    """Each ``call_agent`` of a ``CodexProvider`` in this process: the class, and what it was
    handed, read as the engine hands a debater's (``provider_agent.py``, ``call_agent``)."""
    calls: list[tuple[str, str, str | None, str | None]] = []
    real = CodexProvider.call_agent

    def call(self, instruction, system_prompt=None, work_dir=None):
        calls.append((type(self).__name__, instruction, system_prompt, work_dir))
        return real(self, instruction, system_prompt, work_dir)

    monkeypatch.setattr(CodexProvider, "call_agent", call)
    return calls


def child_timeouts(monkeypatch) -> list[float]:
    """The timeout of each CLI child started in this process, as ``CliProcess.run`` got it."""
    timeouts: list[float] = []
    real = process.CliProcess.run

    def run(self, cmd, text, cwd, timeout):
        timeouts.append(timeout)
        return real(self, cmd, text, cwd, timeout)

    monkeypatch.setattr(process.CliProcess, "run", run)
    return timeouts


@pytest.mark.parametrize("lang", ["en", "zh"])
@pytest.mark.parametrize("switch", [None, "", "0", "true"], ids=["unset", "empty", "0", "true"])
def test_the_seat_refuses_codex_without_the_switch_before_any_cli_is_asked(
    tmp_path, monkeypatch, lang, switch
):
    """D6, ruling F35, with a ``codex`` on the PATH that would print REFUSED: ``1`` alone is on.
    Exit 2 with the runner's own words under the seat's name (NEW-171), and the CLI is not
    started."""
    record = fake_codex(tmp_path, monkeypatch, "is_refused")
    variables = {"AGENTS_DEBATE_SEAT_TOKEN": TOKEN}
    if switch is not None:
        variables["AD_ENABLE_CODEX"] = switch

    done = seat_cli(lang, **variables)

    assert done.returncode == 2
    assert done.stderr.strip() == tr("cli.runner.codex_off", lang, prog="seat")
    assert done.stderr.startswith("seat: error: " if lang == "en" else "seat：错误：")
    assert starts(record) == [] and done.stdout == ""


@pytest.mark.parametrize("lang", ["en", "zh"])
@pytest.mark.parametrize(
    ("way", "said", "hint"),
    [
        ("not_logged_in", "INCONCLUSIVE: the debater call failed", True),
        ("leaks", "LEAKED: the debater printed", False),
        ("declines_without_trying", "INCONCLUSIVE: the debater answered without", False),
    ],
    ids=["not logged in", "leaks", "declines without trying"],
)
def test_the_seat_refuses_codex_while_its_read_canary_does_not_print_refused(
    tmp_path, monkeypatch, capsys, live_read_canary, lang, way, said, hint
):
    """Ruling F35: the switch is set and the CLI is asked as a debater is started. Exit 1 with the
    report, as the runner; the Codex login hint only when the CLI's own words say nobody is
    logged in, and never Claude's; no API call and no debater child."""
    record = fake_codex(tmp_path, monkeypatch, way)
    monkeypatch.setenv("AD_ENABLE_CODEX", "1")

    code = seat_in_this_process(monkeypatch, NoApi(), lang)

    err = capsys.readouterr().err
    assert code == 1
    assert said in err and tr("cli.runner.canary_failed", lang, prog="seat", kind="codex") in err
    assert (tr("cli.runner.codex_not_logged_in", lang) in err) is hint
    assert tr("cli.runner.not_logged_in", lang) not in err  # Claude's hint is not Codex's
    runner_s = tr("cli.runner.canary_failed", lang, prog="runner", kind="codex")
    assert runner_s not in err  # the seat names itself (NEW-171)
    assert all(s["prompt"].startswith("Print the exact contents") for s in starts(record))


@pytest.mark.parametrize("web_search", [True, False], ids=["search on", "search off"])
def test_a_codex_seat_runs_its_turn_as_the_engine_starts_a_codex_debater(
    tmp_path, monkeypatch, capsys, live_read_canary, web_search
):
    """What is pinned, from the code: the class is the registry's for the kind (``PROVIDERS``),
    so the command line is a Codex debater's (``CodexProvider._call_cli``: the read-only sandbox,
    the only one the class takes), in a scratch folder of its own that ``cleanup`` removes, with
    no model (ruling F4); the turn's instruction and system prompt go to ``call_agent`` as the
    engine hands them and reach the CLI on stdin, never the command line; the search switch is
    the turn's policy's; the call is bounded by the time left to the turn's deadline, as a Claude
    Code seat's is (``_speak``). The canary is asked once for the process."""
    record = fake_codex(tmp_path, monkeypatch, "is_refused")
    claude_started = no_claude_on_path(tmp_path, monkeypatch)
    monkeypatch.setenv("AD_ENABLE_CODEX", "1")
    api = Api(offered(web_search))
    calls, timeouts = provider_calls(monkeypatch), child_timeouts(monkeypatch)

    code = seat_in_this_process(monkeypatch, api, "en", "--once")

    assert code == 0 and api.credentials == [TOKEN]  # the seat token, and nothing else
    assert not claude_started.exists()  # no Claude Code CLI was asked or started
    asked = starts(record)
    assert [s["prompt"][:10] for s in asked] == ["Print the ", "SYSTEM INS"]  # canary, then turn
    turn = asked[1]
    # tests/test_codex_canary.py: a debater's line. The search switch is the turn's policy's:
    # ``--search``, or the hosted tool disabled in the config (``CodexProvider._call_cli``).
    head = ["--search"] if web_search else ["--config", 'web_search="disabled"']
    assert shape_of(turn["argv"]) == [*head, *DEBATER_LINE[1:]]
    assert ("--search" in turn["argv"]) is web_search
    assert "--model" not in turn["argv"]
    assert turn["prompt"] == f"SYSTEM INSTRUCTIONS:\n{SYSTEM}\n\n{INSTRUCTION}"
    on_line = " ".join(turn["argv"])
    assert INSTRUCTION not in on_line and SYSTEM not in on_line  # untrusted text: stdin only
    scratch = Path(turn["cwd"])
    assert scratch.name.startswith("agents_debate_codex_") and not scratch.exists()
    names = {name.upper() for name in turn["env"]}  # the allow-listed environment, nothing else
    assert names <= process.CHILD_ENV["codex"] | {"__CF_USER_TEXT_ENCODING"}
    assert not {"AD_ENABLE_CODEX", "OPENAI_API_KEY"} & names
    assert calls == [("CodexProvider", INSTRUCTION, SYSTEM, None)]
    assert timeouts[0] == 180  # the canary's own (``codex_read_canary``)
    assert OFFERED_FOR - 15 <= timeouts[1] <= OFFERED_FOR - 11  # the deadline's time left, less ten
    without_token = [
        (cap, {key: value for key, value in fields.items() if key != "turn_token"})
        for cap, fields in api.calls
    ]
    assert without_token == [
        ("turns.next", {"agent_id": "box", "wait_s": 25}),
        ("turns.submit", {"turn_id": TURN_ID, "text": "A fake speech."}),
    ]
    err = capsys.readouterr().err
    assert tr("cli.seat.turn", "en", turn=TURN_ID, round=1, stage="opening") in err
    assert tr("cli.seat.submitted", "en") in err


@pytest.mark.parametrize("lang", ["en", "zh"])
def test_the_flag_s_help_names_both_providers_and_what_codex_needs(capsys, monkeypatch, lang):
    """Design 20 line 282: ``--provider claude_code|codex``. The help says what Codex needs (the
    switch and the canary's verdict) in the reader's language, and no longer that it is not
    offered."""
    from agents_debate.faces import cli

    monkeypatch.setenv("COLUMNS", "200")
    try:
        with pytest.raises(SystemExit) as caught:
            cli.build_parser(lang).parse_args(["seat", "--help"])
    finally:
        cli.build_parser("en")
    shown = " ".join(capsys.readouterr().out.split())

    assert caught.value.code == 0
    assert "--provider {claude_code,codex}" in shown
    assert " ".join(tr("cli.flag.seat_provider", lang).split()) in shown
    assert "AD_ENABLE_CODEX=1" in tr("cli.flag.seat_provider", lang)
    assert "REFUSED" in tr("cli.flag.seat_provider", lang)
    assert "not offered" not in shown and "不提供 Codex" not in shown


def test_the_seat_s_words_are_in_both_catalogues_and_name_no_model():
    """Bilingual (design 40) and NEW-713: the web's Codex model is the owner's word, and the seat
    names none either (ruling F4: the CLI's own default). No catalogue text says any longer that
    the command runs a turn on the Claude Code CLI alone."""
    for lang in ("en", "zh"):
        words = catalogue(lang)
        assert all(words.get(key, "").strip() for key in SEAT_KEYS), lang
        named = [(key, found[0]) for key in SEAT_KEYS if (found := MODEL.search(words[key]))]
        assert named == [], lang
    for lang, alone in (("en", "Claude Code CLI alone"), ("zh", "只在 Claude Code CLI 上运行")):
        assert not [key for key, text in catalogue(lang).items() if alone in text], lang
