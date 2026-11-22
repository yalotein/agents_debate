"""AgentResult contract validation and codex fail-fast (plan M5.4).

Any provider — shipped or custom — can return an AgentResult that violates
its own contract (success with an empty result, success carrying an error,
failure with no error). The debate used to trust the fields blindly; now the
provider-agent call path validates every result and degrades violations to a
normal failed speech instead of crashing or posting an empty utterance.

Related: orchestrator.setup() must refuse provider_type="codex" up front
(the Codex CLI/provider is not implemented here) instead of letting every
speech fail per-turn after the debate has started.
"""

import pytest

from agents_debate.agents.provider_agent import ProviderAgent
from agents_debate.core.state import create_initial_state
from agents_debate.engine.speaker import create_agent_node
from agents_debate.engine import DebateOrchestrator
from agents_debate.providers.base import AgentResult, validate_agent_result


def valid_success(result_text="a real speech") -> AgentResult:
    return AgentResult(success=True, result=result_text, trajectory=[], metadata={})


def valid_failure() -> AgentResult:
    return AgentResult(success=False, result="", trajectory=[], metadata={}, error="boom")


class TestValidatorBothSides:
    def test_valid_success_passes(self):
        assert validate_agent_result(valid_success()) is None

    def test_valid_failure_passes(self):
        assert validate_agent_result(valid_failure()) is None

    def test_success_with_empty_result_is_violation(self):
        violation = validate_agent_result(valid_success(result_text=""))
        assert violation is not None
        assert "non-empty" in violation

    def test_success_with_whitespace_result_is_violation(self):
        assert validate_agent_result(valid_success(result_text="   \n\t ")) is not None

    def test_success_with_error_set_is_violation(self):
        result = valid_success()
        result.error = "stale error"
        violation = validate_agent_result(result)
        assert violation is not None
        assert "error" in violation

    def test_failure_with_error_none_is_violation(self):
        result = valid_failure()
        result.error = None
        violation = validate_agent_result(result)
        assert violation is not None
        assert "error" in violation

    def test_failure_with_empty_error_is_violation(self):
        result = valid_failure()
        result.error = ""
        assert validate_agent_result(result) is not None


class ContractBreakingProvider:
    """Provider stub returning contract-violating results, like a buggy custom one."""

    def __init__(self, result: AgentResult):
        self._result = result

    def call_agent(self, instruction, system_prompt=None, work_dir=None):
        return self._result

    def stop(self):
        pass


def make_agent(provider) -> ProviderAgent:
    return ProviderAgent(
        name="Pro", persona="chocolate advocate", provider=provider, stance="support"
    )


def agent_state():
    return create_initial_state(
        topic="chocolate vs vanilla", agents=[{"name": "Pro", "stance": "support"}], config={}
    )


class TestCallPathDegrades:

    def test_success_with_empty_result_degrades_to_failed_speech(self):
        agent = make_agent(ContractBreakingProvider(valid_success(result_text="")))
        with pytest.raises(RuntimeError, match="^provider speech failed$"):
            agent.generate_response(agent_state())

    def test_failure_without_error_degrades_with_message_not_none(self):
        broken = valid_failure()
        broken.error = None
        agent = make_agent(ContractBreakingProvider(broken))
        with pytest.raises(RuntimeError, match="^provider speech failed$"):
            agent.generate_response(agent_state())

    def test_valid_result_passes_through_untouched(self):
        agent = make_agent(ContractBreakingProvider(valid_success("my honest speech")))
        response, _ = agent.generate_response(agent_state())
        assert response == "my honest speech"

    def test_provider_error_text_is_not_returned_as_transcript_content(self):
        result = valid_failure()
        result.error = "PRIVATE_PROVIDER_ERROR_CANARY"
        agent = make_agent(ContractBreakingProvider(result))

        with pytest.raises(RuntimeError) as raised:
            agent.generate_response(agent_state())

        assert "PRIVATE_PROVIDER_ERROR_CANARY" not in str(raised.value)


class TaglessAgent:
    """Agent stub that answers with a fixed speech."""

    name = "Bot_1"
    stance = "support"
    role = "Proponent"

    def __init__(self, speech):
        self._speech = speech

    def generate_response(self, state, memory_context=None, extra_context=None):
        return self._speech, []


def run_speech(agent):
    state = create_initial_state(
        "tag compliance", [{"name": "Bot_1", "stance": "support", "role": "Proponent"}], {}
    )
    state["current_round"] = 1
    node = create_agent_node(agent)
    result = node(state)
    return [m for m in result.update["messages"] if m["agent_name"] == "Bot_1"][-1]


class TestSpeechFooterWiring:
    def test_speech_without_footer_lands_marked_absent(self):
        message = run_speech(TaglessAgent("my opinion, stated plainly"))
        assert message["content"] == "my opinion, stated plainly"
        assert message["metadata"]["ledger_parse"] == "absent"
        assert message["metadata"]["footer_code"] == "FOOTER_MISSING"


class TestCodexFailFast:
    def test_fake_unavailable_provider_raises_in_setup(self, monkeypatch):
        from agents_debate.providers.base import AgentProvider

        class UnavailableCodex(AgentProvider):
            # Only is_available(); readiness() comes from the base class.
            def get_name(self):
                return "Codex CLI"

            def call_agent(self, instruction, system_prompt=None, work_dir=None):
                raise AssertionError("not called")

            def is_available(self):
                return False

        monkeypatch.setattr(
            "agents_debate.engine.graph.create_provider",
            lambda provider_type, **kwargs: UnavailableCodex(),
        )
        from agents_debate.core.config import AgentConfig, DebateConfig

        config = DebateConfig(topic="codex debate", agents=[AgentConfig(name="A")])
        orchestrator = DebateOrchestrator(provider_type="codex")
        with pytest.raises(RuntimeError) as excinfo:
            orchestrator.setup(config)
        # The selected CLI's actionable readiness error is surfaced.
        assert "codex" in str(excinfo.value)
        assert "Codex CLI" in str(excinfo.value)

    def test_codex_provider_passes_setup_preflight(self, monkeypatch):
        class ReadyCodex:
            def readiness(self):
                return True, "ready"

            def cleanup(self):
                pass

        monkeypatch.setattr(
            "agents_debate.engine.graph.create_provider",
            lambda provider_type, **kwargs: ReadyCodex(),
        )
        from agents_debate.core.config import AgentConfig, DebateConfig

        config = DebateConfig(topic="codex debate", agents=[AgentConfig(name="A")])
        orchestrator = DebateOrchestrator(provider_type="codex")
        orchestrator.setup(config)
        assert "A" in orchestrator.agents


def test_provider_base_readiness_defaults_to_is_available():
    """A custom provider that only implements is_available() still answers readiness()."""
    from agents_debate.providers.base import AgentProvider

    class CustomProvider(AgentProvider):
        def __init__(self, available):
            self.available = available

        def get_name(self):
            return "Custom CLI"

        def call_agent(self, instruction, system_prompt=None, work_dir=None):
            raise AssertionError("not called")

        def is_available(self):
            return self.available

    assert CustomProvider(True).readiness() == (True, "ready")
    assert CustomProvider(False).readiness() == (False, "Custom CLI is not available")
