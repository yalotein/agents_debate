"""Runner rules that need no services (rescue row 5.2; design 10 sections 1 and 5).

``serve --with-runner`` refuses a bind that is not loopback (B10); the runner refuses Codex,
which has no read canary yet (D6, E13); a stored snapshot comes back as engine state with its
enums, so a resumed moderator sees the same state an unbroken run would.
"""

import json
import subprocess
import sys

from agents_debate.core.state import (
    AgentStance,
    DebateStage,
    MessageRole,
    create_initial_state,
    create_message,
)
from agents_debate.runner.drive import _stage, restore, snapshot


def run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "agents_debate", "--lang", "en", *args],
        capture_output=True, text=True, timeout=60,
    )  # fmt: skip


def test_serve_with_runner_refuses_a_bind_that_is_not_loopback():
    done = run_cli("serve", "--with-runner", "--host", "0.0.0.0")
    assert done.returncode == 2
    assert "B10" in done.stderr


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
