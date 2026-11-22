"""Shared speech pre-checks and the ghost-mode abort contract.

Review 2026-10-04 (M4.7): the pause/stop pre-checks around
``generate_response`` were duplicated inline in agent_node. A killed in-flight
speech raises the ghost-mode abort that agent_node handles.
"""

import pytest
from langgraph.types import Command

from agents_debate.agents.provider_agent import ProviderAgent
from agents_debate.core.message_gateway import MessageGateway
from agents_debate.core.state import DebateStage, create_initial_state
from agents_debate.engine.accept import precheck_speech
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
    def test_clean_gateway_returns_none(self):
        gateway = MessageGateway()
        assert precheck_speech("Bot_1", gateway) is None

    def test_no_gateway_returns_none(self):
        assert precheck_speech("Bot_1", None) is None

    def test_stop_while_paused_terminates_at_judge(self):
        gateway = MessageGateway()
        gateway.request_pause()
        gateway.request_stop()  # releases the pause and flags the stop

        command = precheck_speech("Bot_1", gateway)

        assert isinstance(command, Command)
        assert command.goto == "judge_node"
        assert command.update["termination_status"]["should_terminate"] is True
        assert command.update["current_stage"] == DebateStage.CONCLUDED


class TestGhostModeAbort:
    def test_claude_path_contract_is_the_same_message(self):
        agent = ProviderAgent(
            name="Bot_1",
            persona="an economist",
            provider=FailingProvider(),
        )
        gateway = MessageGateway()
        agent.message_gateway = gateway
        gateway.request_human_intervention("human note")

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
        gateway = MessageGateway()
        gateway.stop_requested = True
        agent.message_gateway = gateway

        with pytest.raises(RuntimeError, match="speech aborted by interrupt"):
            agent.generate_response(_state())

        assert warnings == []

    def test_node_discards_aborted_speech_without_error_message(self):
        from agents_debate.engine.speaker import create_agent_node

        class AbortedAgent:
            name = "Bot_1"
            stance = "support"
            role = "Proponent"

            def generate_response(self, state, memory_context=None, extra_context=None):
                raise RuntimeError("speech aborted by interrupt: process killed")

        gateway = MessageGateway()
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
        from agents_debate.engine.speaker import create_agent_node

        gateway = MessageGateway()

        class LateInterruptAgent:
            name = "Bot_1"
            stance = "support"
            role = "Proponent"

            def generate_response(self, state, memory_context=None, extra_context=None):
                gateway.request_human_intervention("please cover costs", source="human")
                return "my speech", []

        node = create_agent_node(LateInterruptAgent(), memory_client=None, message_gateway=gateway)
        result = node(_state())

        contents = [(m["agent_name"], m["content"]) for m in result.update["messages"]]
        assert contents[-2] == ("Bot_1", "my speech")
        assert contents[-1][0] == "Human" and "please cover costs" in contents[-1][1]
        assert gateway.check_interrupt() is None
