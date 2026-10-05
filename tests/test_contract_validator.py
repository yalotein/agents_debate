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
from agents_debate.orchestrator import DebateOrchestrator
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
        response, resources = agent.generate_response(agent_state())
        assert response.startswith("(Pro failed to speak: AgentResult contract violation")
        assert "non-empty" in response
        assert resources == []

    def test_failure_without_error_degrades_with_message_not_none(self):
        broken = valid_failure()
        broken.error = None
        agent = make_agent(ContractBreakingProvider(broken))
        response, _ = agent.generate_response(agent_state())
        assert response.startswith("(Pro failed to speak: AgentResult contract violation")
        assert "None" not in response

    def test_valid_result_passes_through_untouched(self):
        agent = make_agent(ContractBreakingProvider(valid_success("my honest speech")))
        response, _ = agent.generate_response(agent_state())
        assert response == "my honest speech"


class TestCodexFailFast:
    def test_fake_unavailable_provider_raises_in_setup(self, monkeypatch):
        class UnavailableCodex:
            def is_available(self):
                return False

        monkeypatch.setattr(
            "agents_debate.orchestrator.create_provider",
            lambda provider_type, **kwargs: UnavailableCodex(),
        )
        from agents_debate.core.config import AgentConfig, DebateConfig

        config = DebateConfig(topic="codex debate", agents=[AgentConfig(name="A")])
        orchestrator = DebateOrchestrator(use_provider_agent=True, provider_type="codex")
        with pytest.raises(RuntimeError) as excinfo:
            orchestrator.setup(config)
        # The error must name the provider and list how to fix it
        assert "codex" in str(excinfo.value)
        assert "claude_code" in str(excinfo.value)

    def test_real_codex_stub_refused_in_setup(self):
        from agents_debate.core.config import AgentConfig, DebateConfig

        config = DebateConfig(topic="codex debate", agents=[AgentConfig(name="A")])
        orchestrator = DebateOrchestrator(use_provider_agent=True, provider_type="codex")
        with pytest.raises(RuntimeError) as excinfo:
            orchestrator.setup(config)
        assert "codex" in str(excinfo.value).lower()
        assert "claude_code" in str(excinfo.value)
