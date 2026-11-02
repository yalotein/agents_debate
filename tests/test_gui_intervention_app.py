"""Exercise the rendered Streamlit intervention form through AppTest."""

import pytest
from streamlit.testing.v1 import AppTest

from agents_debate.agents.provider_agent import ProviderAgent
from agents_debate.core.config import AgentConfig, DebateConfig, TerminationConfig
from agents_debate.core.message_gateway import MessageGateway
from agents_debate.orchestrator import DebateOrchestrator
from agents_debate.providers.base import AgentResult
from gui.interventions import submit_gui_intervention

APP = r"""
from types import SimpleNamespace
import streamlit as st
from agents_debate.core.message_gateway import MessageGateway
from gui.app import render_intervention_panel

class StopRecorder:
    def __init__(self):
        self.calls = 0
    def stop(self):
        self.calls += 1

stop_recorder = StopRecorder()
st.session_state.language = "English"
st.session_state.debate_running = True
st.session_state.debate_paused = False
st.session_state.current_round = 2
st.session_state.message_gateway = MessageGateway()
st.session_state.orchestrator = SimpleNamespace(
    agents={"Alice": SimpleNamespace(provider=stop_recorder)}
)
st.session_state.debate_messages = []
render_intervention_panel("English")
"""


@pytest.mark.parametrize("target", ["all", "Alice"])
def test_rendered_intervention_form_commits_gateway_and_transcript_atomically(target):
    app = AppTest.from_string(APP, default_timeout=10).run()
    assert not app.exception
    assert app.selectbox[0].options == ["Broadcast to all agents", "@Alice"]

    app.selectbox[0].set_value("all" if target == "all" else "Alice")
    app.text_input[0].set_value("Please address the strongest counterargument.")
    app.button[0].click().run()

    assert not app.exception
    gateway = app.session_state["message_gateway"]
    assert gateway.check_interrupt()["message"] == "Please address the strongest counterargument."
    assert gateway.check_interrupt()["target_agent"] == (None if target == "all" else "Alice")
    assert len(app.session_state["debate_messages"]) == 1
    transcript = app.session_state["debate_messages"][0]
    assert transcript["role"] == "human_interrupt"
    assert transcript["content"] == "Please address the strongest counterargument."
    assert transcript["metadata"]["target"] == target
    assert app.session_state["orchestrator"].agents["Alice"].provider.calls == 1


@pytest.mark.parametrize("target_agent", [None, "Target"], ids=["broadcast", "targeted"])
def test_gui_intervention_routes_through_graph_and_delivers_request(
    monkeypatch, tmp_path, target_agent
):
    class RecordingProvider:
        def __init__(self):
            self.instructions = []
            self.stop_calls = 0
            self.on_call = None

        def stop(self):
            self.stop_calls += 1

        def call_agent(self, instruction, system_prompt=None, **_kwargs):
            self.instructions.append(instruction)
            if self.on_call is not None:
                self.on_call()
            return AgentResult(
                success=True,
                result="Target agent responded to the human's request.",
                trajectory=[],
                metadata={},
            )

    for name in (
        "MODERATOR_LLM_PROVIDER",
        "MODERATOR_LLM_API_KEY",
        "MINIMAX_API_KEY",
        "OPENAI_API_KEY",
        "OPENROUTER_API_KEY",
        "ANTHROPIC_API_KEY",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("AGENTS_DEBATE_OUTPUTS_DIR", str(tmp_path / "archives"))

    gateway = MessageGateway()
    first_provider, target_provider = RecordingProvider(), RecordingProvider()
    agents = {
        "First": ProviderAgent("First", "first", first_provider),
        "Target": ProviderAgent("Target", "target", target_provider),
    }
    # Match DebateOrchestrator's normal (non-prebuilt) ProviderAgent wiring.
    for agent in agents.values():
        agent.message_gateway = gateway
    orchestrator = DebateOrchestrator(use_provider_agent=True, message_gateway=gateway)
    config = DebateConfig(
        topic="GUI target routing",
        agents=[
            # Stable stance partitioning guarantees First's opening speech;
            # equal neutral stances are otherwise not a robust ordering oracle
            # for this graph-level routing test.
            AgentConfig(name="First", stance="support", role="first"),
            AgentConfig(name="Target", stance="oppose", role="target"),
        ],
        termination=TerminationConfig(max_rounds=1, enable_early_termination=False),
    )
    orchestrator.setup(config, prebuilt_agents=agents)

    submitted = {}

    def interrupt_first_speech():
        if "result" not in submitted:
            submitted["result"] = submit_gui_intervention(
                gateway=gateway,
                orchestrator=orchestrator,
                content="Please address the cost estimate.",
                target_agent=target_agent,
                current_round=1,
            )

    first_provider.on_call = interrupt_first_speech
    result = orchestrator.run_debate()

    assert result["success"] is True
    assert submitted["result"][0] == "accepted"
    assert first_provider.stop_calls >= 1
    assert target_provider.stop_calls == 1
    assert first_provider.instructions
    assert len(first_provider.instructions) == 2
    # In both modes First's in-flight response is aborted. With this stable
    # First→Target opening order, ordinary broadcast routing moves on to
    # Target, while targeted routing independently prioritizes Target.
    assert len(target_provider.instructions) == 1
    if target_agent:
        assert "Please address the cost estimate." in target_provider.instructions[0]
    else:
        follow_up_prompts = first_provider.instructions[1:] + target_provider.instructions
        assert any("Please address the cost estimate." in prompt for prompt in follow_up_prompts), {
            "first_call_count": len(first_provider.instructions),
            "target_call_count": len(target_provider.instructions),
            "speakers": [
                message["agent_name"]
                for message in result["state"]["messages"]
                if message["agent_name"] in agents
            ],
            "transcript": [
                (message["agent_name"], message["content"][:120])
                for message in result["state"]["messages"]
            ],
        }
    messages = result["state"]["messages"]
    speakers = [message["agent_name"] for message in messages if message["agent_name"] in agents]
    expected_priority = ["Target", "First"]
    assert speakers[:2] == expected_priority, {
        "agent_order": result["state"]["agent_order"],
        "speakers": speakers,
        "current_speaker": result["state"]["current_speaker"],
    }
    assert any("Please address the cost estimate." in message["content"] for message in messages)
    assert submitted["result"][1]["metadata"]["target"] == (target_agent or "all")
