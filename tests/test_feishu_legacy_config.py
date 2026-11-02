"""Provider/config parity for the explicitly legacy direct-LLM Feishu example."""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load_example():
    path = ROOT / "examples" / "feishu_debate_config.py"
    spec = importlib.util.spec_from_file_location("feishu_legacy_config_test", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("provider", ["openrouter", "anthropic", "openai", "minimax"])
def test_legacy_feishu_agent_client_uses_resolved_config_provider(provider, monkeypatch):
    example = _load_example()
    monkeypatch.delenv("AI_PROVIDER", raising=False)
    config, chat_id = example.create_debate_config(
        {"feishu_chat_id": "oc_fixture", "ai_provider": provider}, env_overrides=False
    )
    captured = {}

    def fake_create_llm_client(*, provider):
        captured["provider"] = provider.value
        return object()

    monkeypatch.setattr(example, "create_llm_client", fake_create_llm_client)

    client = example.create_agent_llm_client(config)

    assert chat_id == "oc_fixture"
    assert captured["provider"] == provider
    assert client is not None


def test_ai_provider_environment_override_drives_config_and_agent_client(monkeypatch):
    example = _load_example()
    monkeypatch.setenv("AI_PROVIDER", "openai")
    config, _ = example.create_debate_config(
        {"feishu_chat_id": "oc_fixture", "ai_provider": "minimax"}, env_overrides=False
    )
    captured = {}

    def fake_create_llm_client(*, provider):
        captured["provider"] = provider.value
        return object()

    monkeypatch.setattr(example, "create_llm_client", fake_create_llm_client)
    example.create_agent_llm_client(config)

    assert config.ai_provider.value == "openai"
    assert captured["provider"] == "openai"


def test_unknown_ai_provider_fails_instead_of_silently_using_minimax(monkeypatch):
    example = _load_example()
    monkeypatch.delenv("AI_PROVIDER", raising=False)

    with pytest.raises(ValueError, match="Unsupported AI_PROVIDER 'typo'"):
        example.create_debate_config(
            {"feishu_chat_id": "oc_fixture", "ai_provider": "typo"}, env_overrides=False
        )


@pytest.mark.parametrize("provider", ["openrouter", "anthropic", "openai", "minimax"])
def test_legacy_feishu_runtime_passes_matching_client_to_agents_and_orchestrator(
    provider, monkeypatch
):
    example = _load_example()
    monkeypatch.delenv("AI_PROVIDER", raising=False)
    monkeypatch.setenv("FEISHU_GROUP_CHAT_ID", "oc_fixture")
    monkeypatch.setattr(
        example,
        "load_config",
        lambda _path: {
            "ai_provider": provider,
            "agents": {"list": [{"name": "Fixture agent", "stance": "support"}]},
        },
    )

    llm_client = object()
    provider_calls = []

    def fake_create_llm_client(*, provider):
        provider_calls.append(provider.value)
        return llm_client

    monkeypatch.setattr(example, "create_llm_client", fake_create_llm_client)

    bot = object()
    manager = type("Manager", (), {"get_all_bots": lambda self: {"bot_1": bot}})()
    monkeypatch.setattr(
        example,
        "MultiFeishuBotManager",
        type("ManagerFactory", (), {"from_env": staticmethod(lambda: manager)}),
    )

    class FakeAgent:
        def __init__(self, **kwargs):
            self.__dict__.update(kwargs)

    monkeypatch.setattr(example, "FeishuDebateAgent", FakeAgent)

    class FakeOrchestrator:
        def __init__(self, **_kwargs):
            self.setup_args = None

        def setup(self, config, prebuilt_agents):
            self.setup_args = (config, prebuilt_agents)

        def run_debate(self):
            return {"success": True}

    orchestrator = FakeOrchestrator()
    monkeypatch.setattr(example, "DebateOrchestrator", lambda **kwargs: orchestrator)

    result = example.run_feishu_debate()

    assert result["success"] is True
    assert provider_calls == [provider]
    config, agents = orchestrator.setup_args
    assert config.ai_provider.value == provider
    assert agents["Fixture agent"].llm_client is llm_client
    assert agents["Fixture agent"].feishu_provider is bot
