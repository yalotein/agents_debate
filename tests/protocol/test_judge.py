"""The judge seat (B19, design 11 section 7; plan row 3.1, RC-16).

The judge runs on the debate's own agent CLI with web search off and returns
the fixed ``synthesis`` shape. These tests force each outcome with a scripted
provider: a parsed footer is decided; a broken footer keeps the text but is
not decided; a judge that fails twice, a missing judge, a debate with no
speech or a stopped debate gives the honest "no synthesis" result. The
instruction the node builds takes the transcript's entries in one call.
"""

import json
import threading
from typing import Optional

import pytest

from agents_debate.core.config import AgentConfig, DebateConfig, TerminationConfig
from agents_debate.core.state import DebateState, create_initial_state, create_message
from agents_debate.engine.judge import (
    JUDGE_ATTEMPTS,
    NO_SYNTHESIS_LINE,
    JudgeNode,
    parse_judge_output,
)
from agents_debate.engine import DebateOrchestrator
from agents_debate.i18n import tr
from agents_debate.prompts import JUDGE_SYSTEM_PROMPT
from agents_debate.providers.base import AgentResult
from agents_debate.providers.claude_code_provider import ClaudeCodeProvider

FOOTER = {
    "recommendation": "Adopt the pilot first.",
    "confidence": 0.6,
    "blind_spots": [{"text": "Nobody priced the rollout.", "basis": ["A1"]}],
}
VERDICT = "Agreed: a pilot is cheap.\nContested: the timeline."
DECIDED_OUTPUT = f"{VERDICT}\n\n```json\n{json.dumps(FOOTER)}\n```"


class ScriptedJudge:
    """Answers with the scripted outputs in order; None is a failed call."""

    def __init__(self, *outputs: Optional[str]):  # a speech, or None: a failed call
        self.outputs = list(outputs)
        self.calls: list[tuple[str, Optional[str]]] = []  # each instruction and its system prompt
        self.cleaned = False

    def call_agent(
        self, instruction: str, system_prompt: Optional[str] = None, work_dir: Optional[str] = None
    ):
        self.calls.append((instruction, system_prompt))
        output = self.outputs.pop(0)
        if output is None:
            return AgentResult(success=False, result="", trajectory=[], metadata={}, error="x")
        return AgentResult(success=True, result=output, trajectory=[], metadata={})

    def stop(self):
        pass

    def cleanup(self):
        self.cleaned = True


def debate_state(speak: bool = True) -> DebateState:
    state = create_initial_state(
        topic="Run a pilot?",
        agents=[
            {"name": "Pro", "stance": "support", "role": "advocate"},
            {"name": "Con", "stance": "oppose", "role": "critic"},
        ],
        config={},
    )
    state["current_round"] = 1
    if speak:
        state["messages"].append(create_message("Pro", "A pilot is cheap.", state))
    return state


def judge_message(provider, state=None, stop=None):
    command = JudgeNode(provider, stop=stop)(state or debate_state())
    message = command.update["messages"][-1]
    assert message["agent_name"] == "Judge"
    return message


def test_parsed_footer_is_a_decided_synthesis():
    judge = ScriptedJudge(DECIDED_OUTPUT)
    message = judge_message(judge)

    assert message["metadata"]["synthesis"] == {
        "method": "judge_seat",
        "text": VERDICT,
        "recommendation": "Adopt the pilot first.",
        "confidence": 0.6,
        "decisive_claims": [],
        "decided": True,
        "reason": None,
    }
    assert message["metadata"]["blind_spots"] == [
        {"source": "judge_note", "text": "Nobody priced the rollout.", "basis": ["A1"]}
    ]
    assert "Recommendation: Adopt the pilot first." in message["content"]
    assert "```json" not in message["content"]
    [(instruction, system_prompt)] = judge.calls
    assert system_prompt == JUDGE_SYSTEM_PROMPT
    assert "Blind spots" in instruction and "```json" in instruction


def test_the_judges_transcript_is_built_in_one_call(monkeypatch):
    """I-113 (NEW-757): the instruction's transcript entries were built a message at a time,
    ``get_debate_history`` once per message; ``history_entries`` is asked once for the whole
    transcript and says what it said, the line of an empty record included."""
    from agents_debate.core import state as state_module
    from agents_debate.engine import judge as judge_module

    calls = []
    entries = state_module.history_entries

    def counted(messages):
        calls.append(len(messages))
        return entries(messages)

    # Asked by either name: ``get_debate_history`` reads the state module's, the judge may hold its own.
    monkeypatch.setattr(state_module, "history_entries", counted)
    monkeypatch.setattr(judge_module, "history_entries", counted, raising=False)

    state = debate_state()  # one speech
    for seat, text in (("Con", "The full run catches more."), ("Pro", "Then split it.")):
        state["messages"].append(create_message(seat, text, state))
    judge = ScriptedJudge(DECIDED_OUTPUT)
    judge_message(judge, state=state)
    instruction, _ = judge.calls[0]
    assert calls == [3]  # once, for the whole transcript
    history = instruction[instruction.index("## Discussion So Far") :]
    for speech in ("A pilot is cheap.", "The full run catches more.", "Then split it."):
        assert speech in history  # each speech is there, as it was

    # The node asks no judge of a debate with no speech, so the builder is asked directly.
    calls.clear()
    instruction = judge_module.build_judge_instruction(debate_state(speak=False))
    assert calls == [0]  # asked once still, for no message
    assert instruction.count("(No discussion record yet)") == 1  # the line it always had
    assert "[... cut" not in instruction  # an empty record is nothing the cap leaves out


@pytest.mark.parametrize(
    "output",
    [
        VERDICT,  # no footer at all
        f"{VERDICT}\n```json\n{{not json}}\n```",
        f"{VERDICT}\n```json\n{json.dumps(FOOTER | {'extra': 1})}\n```",
        f"{VERDICT}\n```json\n{json.dumps(FOOTER | {'confidence': 1.5})}\n```",
        f"{VERDICT}\n```json\n{json.dumps(FOOTER | {'confidence': True})}\n```",
        f"{VERDICT}\n```json\n{json.dumps({'confidence': 0.5})}\n```",
        f"{DECIDED_OUTPUT}\ntext after the footer",
    ],
)
def test_broken_footer_keeps_text_and_is_not_decided(output):
    message = judge_message(ScriptedJudge(output))
    synthesis = message["metadata"]["synthesis"]

    assert synthesis["method"] == "judge_seat"
    assert synthesis["decided"] is False
    assert synthesis["reason"] == "JUDGE_FOOTER"
    assert synthesis["recommendation"] is None and synthesis["confidence"] is None
    assert synthesis["text"] == output.strip()
    assert message["content"] == output.strip()


def test_only_the_last_fenced_block_is_the_footer():
    prose, footer = parse_judge_output(f'Quoted: ```json\n{{"a": 1}}\n```\n{DECIDED_OUTPUT}')
    assert footer == FOOTER
    assert prose.endswith("Contested: the timeline.")


def test_judge_is_tried_twice_then_gives_no_synthesis():
    judge = ScriptedJudge(None, None)
    message = judge_message(judge)

    assert len(judge.calls) == JUDGE_ATTEMPTS == 2
    synthesis = message["metadata"]["synthesis"]
    assert synthesis["method"] == "none" and synthesis["decided"] is False
    assert synthesis["reason"] == "JUDGE_FAILED"
    assert synthesis["text"] is None and synthesis["recommendation"] is None
    assert message["content"].startswith(NO_SYNTHESIS_LINE)
    assert "Final positions:" in message["content"]


def test_second_attempt_can_still_decide():
    message = judge_message(ScriptedJudge(None, DECIDED_OUTPUT))
    assert message["metadata"]["synthesis"]["decided"] is True


def test_raising_provider_counts_as_a_failed_attempt():
    class Raises:
        calls = 0

        def call_agent(self, instruction, system_prompt=None, work_dir=None):
            Raises.calls += 1
            raise RuntimeError("boom")

    message = judge_message(Raises())
    assert Raises.calls == 2
    assert message["metadata"]["synthesis"]["reason"] == "JUDGE_FAILED"


def test_no_speeches_never_calls_the_judge():
    judge = ScriptedJudge()
    message = judge_message(judge, state=debate_state(speak=False))
    assert judge.calls == []
    assert message["metadata"]["synthesis"]["reason"] == "NO_SPEECHES"


def test_absent_judge_is_reported():
    message = judge_message(None)
    assert message["metadata"]["synthesis"]["reason"] == "JUDGE_ABSENT"


def test_a_stopped_debate_has_no_synthesis_and_no_judge_call():
    stop = threading.Event()
    stop.set()
    judge = ScriptedJudge(DECIDED_OUTPUT)
    message = judge_message(judge, stop=stop)
    assert judge.calls == []
    assert message["metadata"]["synthesis"]["reason"] == "STOPPED"
    assert message["content"].startswith(tr("speech_outcome.STOPPED", "en") + " ")  # F19


def test_a_stop_during_the_judge_call_is_not_retried():
    stop = threading.Event()

    class StoppedMidCall(ScriptedJudge):
        def call_agent(self, instruction, system_prompt=None, work_dir=None):
            stop.set()  # the runner's cancel kills the call in flight
            return super().call_agent(instruction, system_prompt, work_dir)

    judge = StoppedMidCall(None, DECIDED_OUTPUT)
    message = judge_message(judge, stop=stop)
    assert len(judge.calls) == 1
    assert message["metadata"]["synthesis"]["reason"] == "STOPPED"


def test_setup_gives_the_judge_the_debate_cli_with_web_search_off(monkeypatch):
    monkeypatch.setattr(ClaudeCodeProvider, "readiness", lambda self: (True, "ready"))
    config = DebateConfig(
        topic="judge sandbox",
        agents=[AgentConfig(name="A"), AgentConfig(name="B")],
        provider_config={"web_search": True, "model": "haiku"},
    )
    orchestrator = DebateOrchestrator(provider_type="claude_code")
    orchestrator.setup(config)

    judge = orchestrator.judge_provider
    assert isinstance(judge, ClaudeCodeProvider) and judge.model == "haiku"
    assert judge.supports_web_research() is False
    assert judge._tool_policy_args()[:2] == ["--tools", ""]
    # Debaters keep the search they were configured with.
    assert orchestrator.agents["A"].provider.supports_web_research() is True
    orchestrator.stop_all_providers()


def test_run_result_carries_the_synthesis_and_the_judge_is_cleaned_up():

    class Agent:
        def __init__(self, name):
            self.name, self.stance, self.role, self.provider = name, "neutral", "participant", None

        def generate_response(self, state, memory_context=None):
            return f"speech from {self.name}", []

    config = DebateConfig(
        topic="scripted judge",
        agents=[AgentConfig(name=n, role="participant") for n in ("A", "B")],
        termination=TerminationConfig(max_rounds=1),
    )
    orchestrator = DebateOrchestrator()
    orchestrator.setup(config, prebuilt_agents={n: Agent(n) for n in ("A", "B")})
    assert orchestrator.judge_provider is None  # prebuilt agents bypass the CLI
    orchestrator.judge_provider = judge = ScriptedJudge(DECIDED_OUTPUT)
    orchestrator._build_workflow()

    result = orchestrator.run_debate()

    assert result["synthesis"]["decided"] is True
    assert result["synthesis"]["recommendation"] == "Adopt the pilot first."
    assert "speech from A" in judge.calls[0][0]
    assert judge.cleaned is True
    assert result["state"]["messages"][-1]["metadata"]["synthesis"] == result["synthesis"]


def test_the_judge_message_keeps_the_model_the_judge_was_started_with():
    """R1 lenses:ADENG-1: the result names the model the verdict was written on, so the judge's
    message keeps the one its provider was started with; a provider without one (the CLI's own
    default) keeps null."""

    class OnModel(ScriptedJudge):
        model = "opus"

    assert judge_message(OnModel(DECIDED_OUTPUT))["metadata"]["judge_model"] == "opus"
    assert judge_message(ScriptedJudge(DECIDED_OUTPUT))["metadata"]["judge_model"] is None


def test_the_judge_message_names_no_model_when_no_judge_was_started():
    """R2 lenses:ADENG-23: the node wrote judge_model on its message also when it started no
    judge (a stop, a debate with no accepted speech), so a debate the runner stopped named in
    method.judge a model no judge ran on, while the same stop through the API named null. The
    model is named when the judge was started, a failed call included: it was started with it."""

    class OnModel(ScriptedJudge):
        model = "opus"

    stopped = threading.Event()
    stopped.set()
    for started_none in (
        judge_message(OnModel(), stop=stopped),
        judge_message(OnModel(), state=debate_state(speak=False)),
    ):
        assert started_none["metadata"]["judge_model"] is None
        assert started_none["metadata"]["synthesis"]["method"] == "none"
    assert OnModel().calls == []  # the judge CLI was never asked in either

    failed = OnModel(None, None)  # started, and each of its calls failed
    message = judge_message(failed)
    assert message["metadata"]["judge_model"] == "opus" and len(failed.calls) == JUDGE_ATTEMPTS


def test_a_debate_in_which_every_speech_failed_never_calls_the_judge():
    """R1 lenses:ADENG-4: a failed speech is a transcript line with the agent role, so the
    guard counted such lines as speeches and asked for a verdict over a debate nobody spoke in."""
    from types import SimpleNamespace

    from agents_debate.engine.accept import failed_speech_command

    state = debate_state(speak=False)
    for name in ("Pro", "Con"):
        command = failed_speech_command(SimpleNamespace(name=name), state, [])
        state["messages"], state["agents"] = command.update["messages"], command.update["agents"]
    room = create_message("Human", "A note from the room.", state)
    room["metadata"]["interrupt"] = True
    state["messages"].append(room)

    judge = ScriptedJudge(DECIDED_OUTPUT)
    message = judge_message(judge, state=state)

    assert judge.calls == []
    assert message["metadata"]["synthesis"]["reason"] == "NO_SPEECHES"


def test_decisive_claims_name_claims_of_the_ledger_the_judge_was_shown():
    """R1 lenses:ADENG-8: a decisive label that named no claim was stored in the result and
    published to memory as what the verdict rests on; debater footers get the opposite care."""
    state = debate_state()
    state["ledger"] = [
        {"type": "claim.added", "label": "A1", "seat": "A", "round": 1, "text": "A pilot is cheap.", "evidence": []},
        {"type": "claim.added", "label": "B1", "seat": "B", "round": 1, "text": "The timeline slips.", "evidence": []},
    ]  # fmt: skip
    footer = FOOTER | {"decisive_claims": ["B3", "A1"]}
    output = f"{VERDICT}\n\n```json\n{json.dumps(footer)}\n```"

    message = judge_message(ScriptedJudge(output), state=state)

    synthesis = message["metadata"]["synthesis"]
    assert synthesis["decided"] is True
    assert synthesis["decisive_claims"] == ["A1"]  # B3 is no claim of this debate
