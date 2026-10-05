"""The documented Feishu entrypoint runs the architecture of record.

Review 2026-10-04 H-09: `python examples/feishu_debate.py` built legacy
FeishuDebateAgent objects driven by a MiniMax API key, contradicting the
README's "no LLM API keys needed" and "debaters are Claude Code CLI sessions".
"""

import importlib.util
import pathlib

import pytest

dotenv = pytest.importorskip("dotenv", reason="the example loads .env")


def _load_script():
    path = pathlib.Path(__file__).resolve().parents[1] / "examples" / "feishu_debate.py"
    spec = importlib.util.spec_from_file_location("feishu_debate_example", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _FakeBot:
    pass


class _FakeManager:
    def __init__(self, count):
        self._bots = {f"bot_{i}": _FakeBot() for i in range(count)}

    def get_all_bots(self):
        return dict(self._bots)


class _FakeOrchestrator:
    last = None

    def __init__(self, **kwargs):
        self.kwargs = kwargs
        self.setup_args = None

    def setup(self, config, prebuilt_agents=None):
        self.setup_args = (config, prebuilt_agents)
        _FakeOrchestrator.last = self

    def run_debate(self):
        return {"conclusion": "done"}


def test_run_feishu_debate_builds_provider_agents(monkeypatch):
    script = _load_script()
    monkeypatch.setenv("FEISHU_GROUP_CHAT_ID", "oc_test")

    created = []

    class _FakeAgent:
        def __init__(self, name, kwargs):
            self.name = name
            self.stance = kwargs.get("stance", "neutral")
            self.role = kwargs.get("role", "agent")

    def fake_factory(*args, **kwargs):
        created.append((kwargs["name"], kwargs))
        return _FakeAgent(kwargs["name"], kwargs)

    monkeypatch.setattr(
        script,
        "MultiFeishuBotManager",
        type("M", (), {"from_env": staticmethod(lambda: _FakeManager(3))}),
    )
    monkeypatch.setattr(script, "create_feishu_provider_agent", fake_factory)
    monkeypatch.setattr(script, "DebateOrchestrator", _FakeOrchestrator)

    script.run_feishu_debate()

    assert [name for name, _ in created] == [
        "Bot_1",
        "Bot_2",
        "Bot_3",
    ], "every debater must be a provider agent"
    stances = {name: kwargs.get("stance") for name, kwargs in created}
    assert stances == {"Bot_1": "support", "Bot_2": "oppose", "Bot_3": "neutral"}
    assert all(kwargs.get("chat_id") == "oc_test" for _, kwargs in created)

    config, prebuilt = _FakeOrchestrator.last.setup_args
    assert set(prebuilt) == {"Bot_1", "Bot_2", "Bot_3"}


def test_the_script_has_no_llm_api_key_path():
    """No minimax default, no create_llm_client: debaters are CLI sessions."""
    source = (
        pathlib.Path(__file__).resolve().parents[1] / "examples" / "feishu_debate.py"
    ).read_text()
    assert "minimax" not in source.lower()
    assert "create_llm_client" not in source
    assert "FeishuDebateAgent" not in source
