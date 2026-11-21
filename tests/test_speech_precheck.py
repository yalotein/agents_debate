"""Shared speech pre-checks and the ghost-mode abort contract.

Review 2026-10-04 (M4.7): the pause/stop pre-checks around
``generate_response`` were duplicated inline in agent_node, and
FeishuProviderAgent recorded a killed in-flight speech as
"(failed to speak)" instead of raising the ghost-mode abort the claude
path (ProviderAgent) raises and agent_node already handles.
"""

import pytest
from langgraph.types import Command

from agents_debate.agents.feishu_provider_agent import FeishuProviderAgent
from agents_debate.agents.provider_agent import ProviderAgent
from agents_debate.core.message_gateway import get_message_gateway, reset_message_gateway
from agents_debate.core.state import DebateStage, create_initial_state
from agents_debate.nodes.agent_node import precheck_speech
from agents_debate.providers.base import AgentResult


class FailingProvider:
    """Provider whose call is killed mid-flight (success=False)."""

    def call_agent(self, instruction, system_prompt=None, **kwargs):
        return AgentResult(
            success=False,
            result="",
            trajectory=[],
            metadata={},
            error="process killed by interrupt",
        )

    def stop(self):
        pass


def _state():
    return create_initial_state(
        "Should we adopt a 4-day work week?",
        [{"name": "Bot_1", "stance": "support", "role": "Proponent"}],
        {},
    )


class TestPrecheckSpeech:
    def setup_method(self):
        reset_message_gateway()

    def test_clean_gateway_returns_none(self):
        gateway = get_message_gateway()
        assert precheck_speech("Bot_1", gateway) is None

    def test_no_gateway_returns_none(self):
        assert precheck_speech("Bot_1", None) is None

    def test_stop_while_paused_terminates_at_judge(self):
        gateway = get_message_gateway()
        gateway.request_pause()
        gateway.request_stop()  # releases the pause and flags the stop

        command = precheck_speech("Bot_1", gateway)

        assert isinstance(command, Command)
        assert command.goto == "judge_node"
        assert command.update["termination_status"]["should_terminate"] is True
        assert command.update["current_stage"] == DebateStage.CONCLUDED


class TestGhostModeAbort:
    def setup_method(self):
        reset_message_gateway()

    def test_feishu_agent_raises_when_killed_by_interrupt(self):
        agent = FeishuProviderAgent(
            name="Bot_1",
            feishu_provider=object(),
            chat_id="chat",
            persona="an economist",
        )
        agent.provider = FailingProvider()
        gateway = get_message_gateway()
        gateway.request_interrupt("human note")

        with pytest.raises(RuntimeError, match="speech aborted by interrupt"):
            agent.generate_response(_state())

    def test_feishu_agent_stopped_debate_also_raises(self):
        agent = FeishuProviderAgent(
            name="Bot_1",
            feishu_provider=object(),
            chat_id="chat",
            persona="an economist",
        )
        agent.provider = FailingProvider()
        get_message_gateway().stop_requested = True

        with pytest.raises(RuntimeError, match="speech aborted by interrupt"):
            agent.generate_response(_state())

    def test_feishu_agent_failure_without_interrupt_raises(self):
        agent = FeishuProviderAgent(
            name="Bot_1",
            feishu_provider=object(),
            chat_id="chat",
            persona="an economist",
        )
        agent.provider = FailingProvider()

        with pytest.raises(RuntimeError, match="^provider speech failed$"):
            agent.generate_response(_state())

    def test_claude_path_contract_is_the_same_message(self):
        agent = ProviderAgent(
            name="Bot_1",
            persona="an economist",
            provider=FailingProvider(),
        )
        gateway = get_message_gateway()
        gateway.request_interrupt("human note")

        with pytest.raises(RuntimeError, match="speech aborted by interrupt"):
            agent.generate_response(_state())

    def test_errorless_cli_abort_does_not_emit_contract_warning(self, monkeypatch):
        from agents_debate.providers import base as provider_base

        class KilledProvider(FailingProvider):
            def call_agent(self, instruction, system_prompt=None, **kwargs):
                return AgentResult(
                    success=False,
                    result="",
                    trajectory=[],
                    metadata={},
                    error=None,
                )

        warnings = []
        monkeypatch.setattr(provider_base, "print_warning", warnings.append)
        agent = ProviderAgent(name="Bot_1", persona="an economist", provider=KilledProvider())
        gateway = get_message_gateway()
        gateway.stop_requested = True
        agent.message_gateway = gateway

        with pytest.raises(RuntimeError, match="speech aborted by interrupt"):
            agent.generate_response(_state())

        assert warnings == []

    def test_node_discards_aborted_speech_without_error_message(self):
        from agents_debate.nodes.agent_node import create_agent_node

        class AbortedAgent:
            name = "Bot_1"
            stance = "support"
            role = "Proponent"

            def generate_response(self, state, memory_context=None, extra_context=None):
                raise RuntimeError("speech aborted by interrupt: process killed")

        gateway = get_message_gateway()
        state = _state()
        node = create_agent_node(AbortedAgent(), memory_client=None, message_gateway=gateway)
        result = node(state)

        assert result.goto == "moderator"
        # Ghost mode: the aborted speech leaves nothing behind — no failure
        # utterance, no state change (a non-ghost path would carry messages).
        assert not result.update

    def test_untargeted_late_interrupt_is_kept_after_the_speech(self):
        """RC-20 (DTR-05): an interrupt that lands while the speech is finishing
        was cleared from the gateway but never written to the transcript."""
        from agents_debate.core.message_gateway import MessageGateway
        from agents_debate.nodes.agent_node import create_agent_node

        gateway = MessageGateway()

        class LateInterruptAgent:
            name = "Bot_1"
            stance = "support"
            role = "Proponent"

            def generate_response(self, state, memory_context=None, extra_context=None):
                gateway.request_interrupt("please cover costs", source="human")
                return "my speech", []

        node = create_agent_node(LateInterruptAgent(), memory_client=None, message_gateway=gateway)
        result = node(_state())

        contents = [(m["agent_name"], m["content"]) for m in result.update["messages"]]
        assert contents[-2] == ("Bot_1", "my speech")
        assert contents[-1][0] == "Human" and "please cover costs" in contents[-1][1]
        assert gateway.check_interrupt() is None
