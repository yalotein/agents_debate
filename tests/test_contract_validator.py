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

import importlib.util
import json
from pathlib import Path

import pytest

from agents_debate.agents.provider_agent import ProviderAgent
from agents_debate.core.message_gateway import reset_message_gateway
from agents_debate.core.state import create_initial_state
from agents_debate.nodes.agent_node import create_agent_node
from agents_debate.orchestrator import DebateOrchestrator
from agents_debate.providers.base import AgentResult, validate_agent_result
from agents_debate.utils.export import DebateExporter
from agents_debate.utils.speech_compliance import speech_tag_compliance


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
    @pytest.fixture(autouse=True)
    def clean_message_gateway(self):
        reset_message_gateway()
        yield
        reset_message_gateway()

    def test_success_with_empty_result_degrades_to_failed_speech(self):
        agent = make_agent(ContractBreakingProvider(valid_success(result_text="")))
        response, resources = agent.generate_response(agent_state())
        assert response == "(Pro failed to speak; see sanitized diagnostics)"
        assert "non-empty" not in response
        assert resources == []

    def test_failure_without_error_degrades_with_message_not_none(self):
        broken = valid_failure()
        broken.error = None
        agent = make_agent(ContractBreakingProvider(broken))
        response, _ = agent.generate_response(agent_state())
        assert response == "(Pro failed to speak; see sanitized diagnostics)"
        assert "None" not in response

    def test_valid_result_passes_through_untouched(self):
        agent = make_agent(ContractBreakingProvider(valid_success("my honest speech")))
        response, _ = agent.generate_response(agent_state())
        assert response == "my honest speech"

    def test_provider_error_text_is_not_returned_as_transcript_content(self):
        result = valid_failure()
        result.error = "PRIVATE_PROVIDER_ERROR_CANARY"
        agent = make_agent(ContractBreakingProvider(result))

        response, _ = agent.generate_response(agent_state())

        assert response == "(Pro failed to speak; see sanitized diagnostics)"
        assert "PRIVATE_PROVIDER_ERROR_CANARY" not in response


class TestSpeechTagCompliance:
    """The other M5.4 contract: the (R{round} | evidence: ...) tag per speech."""

    def test_speech_with_round_and_evidence_tag_passes(self):
        assert (
            speech_tag_compliance("Reason one. (R2 | evidence: Zhao 2024, https://x.y/1)", 2) == {}
        )

    def test_general_observation_tag_passes(self):
        assert speech_tag_compliance("Reason one. (R3 | general observation)", 3) == {}

    def test_speech_missing_tags_is_flagged(self):
        meta = speech_tag_compliance("A speech with reasons but no tags at all.", 2)
        assert meta["tag_compliance"] is False
        assert "tag" in meta["reason"]

    def test_speech_tagging_the_wrong_round_is_flagged(self):
        meta = speech_tag_compliance("Reason one. (R1 | general observation)", 2)
        assert meta["tag_compliance"] is False

    def test_human_style_acknowledgement_without_tags_is_flagged(self):
        # Mention replies and short acknowledgements obey the same contract.
        meta = speech_tag_compliance("收到，谢谢你的评论！", 1)
        assert meta["tag_compliance"] is False


class TaglessAgent:
    """Agent stub whose speeches carry no round+evidence tags."""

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


class TestTagComplianceWiring:
    def test_untagged_speech_lands_with_non_compliance_metadata(self):
        message = run_speech(TaglessAgent("my untagged opinion, stated plainly"))
        assert message["content"] == "my untagged opinion, stated plainly"
        assert message["metadata"]["tag_compliance"] is False
        assert message["metadata"]["reason"]

    def test_tagged_speech_lands_without_metadata_flag(self):
        message = run_speech(TaglessAgent("Reason. (R1 | evidence: Zhao 2024, https://x.y/1)"))
        assert message["metadata"].get("tag_compliance") is not False

    def test_export_carries_the_metadata(self, tmp_path):
        message = run_speech(TaglessAgent("no tags here"))
        state = create_initial_state(
            "tag compliance", [{"name": "Bot_1", "stance": "support", "role": "Proponent"}], {}
        )
        state["messages"] = [message]
        path = DebateExporter.export_to_json(state, output_path=str(tmp_path / "e.json"))
        exported = json.loads(Path(path).read_text())
        assert exported["messages"][0]["metadata"]["tag_compliance"] is False

    def test_export_archive_is_private_and_created_atomically(self, tmp_path):
        message = run_speech(TaglessAgent("private transcript"))
        state = create_initial_state(
            "tag compliance", [{"name": "Bot_1", "stance": "support", "role": "Proponent"}], {}
        )
        state["messages"] = [message]
        destination = tmp_path / "private.json"

        DebateExporter.export_to_json(state, output_path=str(destination))

        assert destination.stat().st_mode & 0o777 == 0o600
        assert json.loads(destination.read_text())["messages"][0]["content"] == "private transcript"
        assert list(tmp_path.iterdir()) == [destination]

    def test_failed_export_leaves_no_partial_json_or_temporary_file(self, tmp_path, monkeypatch):
        import agents_debate.utils.export as export_module

        message = run_speech(TaglessAgent("private transcript"))
        state = create_initial_state(
            "tag compliance", [{"name": "Bot_1", "stance": "support", "role": "Proponent"}], {}
        )
        state["messages"] = [message]
        destination = tmp_path / "private.json"

        def fail_dump(*args, **kwargs):
            raise OSError("simulated disk write failure")

        monkeypatch.setattr(export_module.json, "dump", fail_dump)
        with pytest.raises(OSError, match="simulated disk write failure"):
            DebateExporter.export_to_json(state, output_path=str(destination))

        assert not destination.exists()
        assert list(tmp_path.iterdir()) == []

    def test_export_creates_missing_unicode_path_and_replaces_collision(self, tmp_path):
        message = run_speech(TaglessAgent("new transcript"))
        state = create_initial_state(
            "unicode archive", [{"name": "Bot_1", "stance": "support", "role": "Proponent"}], {}
        )
        state["messages"] = [message]
        destination = tmp_path / "缺失目录" / "辩论结果.json"
        destination.parent.mkdir()
        destination.write_text("old archive", encoding="utf-8")

        exported_path = DebateExporter.export_to_json(state, output_path=str(destination))

        assert Path(exported_path) == destination
        assert json.loads(destination.read_text(encoding="utf-8"))["messages"][0]["content"] == (
            "new transcript"
        )
        assert list(destination.parent.iterdir()) == [destination]


@pytest.fixture(scope="module")
def gui():
    app_path = Path(__file__).resolve().parents[1] / "gui" / "app.py"
    spec = importlib.util.spec_from_file_location("agents_debate_gui_app_tag_test", app_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestGuiTagBadge:
    def test_non_compliant_speech_gets_a_badge(self, gui):
        badge = gui.tag_badge({"metadata": {"tag_compliance": False, "reason": "no tag"}})
        assert badge, "a non-compliant speech must surface a visible badge"
        assert "tag" in badge.lower()

    def test_compliant_speech_gets_no_badge(self, gui):
        assert gui.tag_badge({"metadata": {}}) == ""
        assert gui.tag_badge({}) == ""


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
            "agents_debate.orchestrator.create_provider",
            lambda provider_type, **kwargs: UnavailableCodex(),
        )
        from agents_debate.core.config import AgentConfig, DebateConfig

        config = DebateConfig(topic="codex debate", agents=[AgentConfig(name="A")])
        orchestrator = DebateOrchestrator(use_provider_agent=True, provider_type="codex")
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
            "agents_debate.orchestrator.create_provider",
            lambda provider_type, **kwargs: ReadyCodex(),
        )
        from agents_debate.core.config import AgentConfig, DebateConfig

        config = DebateConfig(topic="codex debate", agents=[AgentConfig(name="A")])
        orchestrator = DebateOrchestrator(use_provider_agent=True, provider_type="codex")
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
