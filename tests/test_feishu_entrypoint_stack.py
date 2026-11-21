"""The documented Feishu entrypoint runs the architecture of record.

Review 2026-10-04 H-09: `python examples/feishu_debate.py` built legacy
FeishuDebateAgent objects driven by a MiniMax API key, contradicting the
README's "no LLM API keys needed" and "debaters are Claude Code CLI sessions".
"""

import importlib.util
import pathlib
import sys
import time
from types import SimpleNamespace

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
    monkeypatch.setenv("DEBATE_MAX_ROUNDS", "1")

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
    assert config.termination.max_rounds == 1


def test_run_feishu_debate_uses_real_feishu_names_for_roles_and_stances(monkeypatch):
    script = _load_script()
    monkeypatch.setenv("FEISHU_GROUP_CHAT_ID", "oc_test")
    created = []

    class _NamedBot:
        def __init__(self, display_name):
            self.display_name = display_name

        def get_bot_display_name(self):
            return self.display_name

    class _NamedManager:
        def get_all_bots(self):
            return {
                "bot_0": _NamedBot("反对者"),
                "bot_1": _NamedBot("中立者"),
                "bot_2": _NamedBot("支持者"),
            }

    class _FakeAgent:
        def __init__(self, name, kwargs):
            self.name = name
            self.stance = kwargs["stance"]
            self.role = kwargs["role"]

    def fake_factory(*args, **kwargs):
        created.append((kwargs["name"], kwargs))
        return _FakeAgent(kwargs["name"], kwargs)

    monkeypatch.setattr(script, "MultiFeishuBotManager", type("M", (), {}))
    monkeypatch.setattr(script, "create_feishu_provider_agent", fake_factory)
    monkeypatch.setattr(script, "DebateOrchestrator", _FakeOrchestrator)

    script.run_feishu_debate(bot_manager=_NamedManager())

    assert _FakeOrchestrator.last.kwargs["bot_name_mapping"] == {
        "Bot_1": "反对者",
        "Bot_2": "中立者",
        "Bot_3": "支持者",
        "Bot_4": "研究员",
    }
    assert {name: kwargs["stance"] for name, kwargs in created} == {
        "Bot_1": "oppose",
        "Bot_2": "neutral",
        "Bot_3": "support",
    }


@pytest.mark.parametrize("raw", ["0", "21", "many"])
def test_invalid_feishu_round_limit_fails_before_starting_debate(monkeypatch, capsys, raw):
    script = _load_script()
    monkeypatch.setenv("FEISHU_GROUP_CHAT_ID", "oc_test")
    monkeypatch.setenv("DEBATE_MAX_ROUNDS", raw)
    monkeypatch.setattr(
        script,
        "MultiFeishuBotManager",
        type("M", (), {"from_env": staticmethod(lambda: _FakeManager(2))}),
    )

    class _NeverStartOrchestrator:
        def __init__(self, **kwargs):
            raise AssertionError("invalid round count must fail before orchestrator startup")

    monkeypatch.setattr(script, "DebateOrchestrator", _NeverStartOrchestrator)
    assert script.run_feishu_debate() == 2
    assert "DEBATE_MAX_ROUNDS must be an integer from 1 to 20" in capsys.readouterr().out


def test_run_feishu_debate_supports_fourth_default_bot(monkeypatch):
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
        type("M", (), {"from_env": staticmethod(lambda: _FakeManager(4))}),
    )
    monkeypatch.setattr(script, "create_feishu_provider_agent", fake_factory)
    monkeypatch.setattr(script, "DebateOrchestrator", _FakeOrchestrator)

    script.run_feishu_debate()

    assert [name for name, _ in created] == ["Bot_1", "Bot_2", "Bot_3", "Bot_4"]
    assert created[3][1]["role"] == "研究员 expert"
    assert created[3][1]["stance"] == "neutral"
    config, prebuilt = _FakeOrchestrator.last.setup_args
    assert set(prebuilt) == {"Bot_1", "Bot_2", "Bot_3", "Bot_4"}
    assert _FakeOrchestrator.last.kwargs["bot_name_mapping"]["Bot_4"] == "研究员"


def test_run_feishu_debate_aborts_with_only_one_bot(monkeypatch, capsys):
    script = _load_script()
    monkeypatch.setenv("FEISHU_GROUP_CHAT_ID", "oc_test")
    monkeypatch.setattr(
        script,
        "MultiFeishuBotManager",
        type("M", (), {"from_env": staticmethod(lambda: _FakeManager(1))}),
    )
    monkeypatch.setattr(
        script,
        "create_feishu_provider_agent",
        lambda *_args, **_kwargs: pytest.fail("single-bot config must not create an agent"),
    )
    monkeypatch.setattr(
        script,
        "DebateOrchestrator",
        lambda *_args, **_kwargs: pytest.fail("single-bot config must not start orchestration"),
    )

    script.run_feishu_debate()

    assert "At least 2 Feishu bots are required" in capsys.readouterr().out


def test_longpoll_mode_aborts_before_starting_one_bot_poller(monkeypatch, capsys):
    script = _load_script()
    monkeypatch.setenv("FEISHU_GROUP_CHAT_ID", "oc_test")
    monkeypatch.setattr(
        script,
        "MultiFeishuBotManager",
        type("M", (), {"from_env": staticmethod(lambda: _FakeManager(1))}),
    )
    monkeypatch.setattr(
        script,
        "run_feishu_debate",
        lambda *_args, **_kwargs: pytest.fail("single-bot long-poll must not start a debate"),
    )

    script.run_with_longpoll()

    assert "At least 2 Feishu bots are required" in capsys.readouterr().out


def test_webhook_mode_aborts_before_server_start_with_one_bot(monkeypatch, capsys):
    script = _load_script()
    monkeypatch.setenv("FEISHU_GROUP_CHAT_ID", "oc_test")
    monkeypatch.setattr(
        script,
        "MultiFeishuBotManager",
        type("M", (), {"from_env": staticmethod(lambda: _FakeManager(1))}),
    )
    monkeypatch.setattr(
        script,
        "DebateOrchestrator",
        lambda *_args, **_kwargs: pytest.fail("single-bot webhook must not start a debate"),
    )

    fake_uvicorn = SimpleNamespace(
        Config=lambda *_args, **_kwargs: pytest.fail("single-bot config must not bind a server"),
        Server=lambda *_args, **_kwargs: pytest.fail("single-bot config must not start a server"),
    )
    monkeypatch.setitem(sys.modules, "uvicorn", fake_uvicorn)
    from agents_debate.server import webhook_server

    monkeypatch.setattr(
        webhook_server,
        "create_app",
        lambda **_kwargs: pytest.fail("single-bot config must not build a webhook app"),
    )

    script.run_webhook_only()

    assert "At least 2 Feishu bots are required" in capsys.readouterr().out


def test_the_script_has_no_llm_api_key_path():
    """No minimax default, no create_llm_client: debaters are CLI sessions."""
    source = (
        pathlib.Path(__file__).resolve().parents[1] / "examples" / "feishu_debate.py"
    ).read_text()
    assert "minimax" not in source.lower()
    assert "create_llm_client" not in source
    assert "FeishuDebateAgent" not in source


def test_fourth_bot_recommendation_matches_default_alias():
    script = _load_script()
    guide = (
        pathlib.Path(__file__).resolve().parents[1] / "docs" / "feishu_setup_guide.md"
    ).read_text()
    gui_source = (pathlib.Path(__file__).resolve().parents[1] / "gui" / "app.py").read_text()
    assert script.DEFAULT_BOT_NAME_MAPPING["Bot_4"] == "研究员"
    assert "2-4 recommended: pro / con / neutral / researcher" in gui_source
    assert "建议 2-4 个：正方 / 反方 / 中立 / 研究员" in gui_source
    assert "`研究员` (Bot_4)" in guide
    assert "configure slots contiguously starting at `_1`" in guide


def test_webhook_mode_shares_process_and_gateway_with_the_debate(monkeypatch):
    script = _load_script()
    manager = _FakeManager(2)
    monkeypatch.setenv("FEISHU_GROUP_CHAT_ID", "oc_test")
    monkeypatch.setenv("FEISHU_VERIFICATION_TOKEN_1", "synthetic-one")
    monkeypatch.setenv("FEISHU_VERIFICATION_TOKEN_2", "synthetic-two")
    monkeypatch.setattr(
        script,
        "MultiFeishuBotManager",
        type("M", (), {"from_env": staticmethod(lambda: manager)}),
    )

    class _FakeAgent:
        def __init__(self, name, kwargs):
            self.name = name
            self.stance = kwargs.get("stance", "neutral")
            self.role = kwargs.get("role", "agent")

    monkeypatch.setattr(
        script,
        "create_feishu_provider_agent",
        lambda *args, **kwargs: _FakeAgent(kwargs["name"], kwargs),
    )
    monkeypatch.setattr(script, "DebateOrchestrator", _FakeOrchestrator)

    app_calls = []

    def fake_create_app(**kwargs):
        app_calls.append(kwargs)
        return object()

    from agents_debate.server import webhook_server

    monkeypatch.setattr(webhook_server, "create_app", fake_create_app)
    server_instances = []

    class _FakeServer:
        def __init__(self, config):
            self.config = config
            self.started = False
            self.should_exit = False
            server_instances.append(self)

        def run(self):
            self.started = True
            while not self.should_exit:
                time.sleep(0.001)

    fake_uvicorn = SimpleNamespace(
        Config=lambda app, **kwargs: (app, kwargs),
        Server=_FakeServer,
    )
    monkeypatch.setitem(sys.modules, "uvicorn", fake_uvicorn)

    script.run_webhook_only()

    assert len(app_calls) == 1
    assert app_calls[0]["bot_manager"] is manager
    assert app_calls[0]["strict_bot_tokens"] is True
    assert app_calls[0]["verification_tokens"] == {
        "bot_0": "synthetic-one",
        "bot_1": "synthetic-two",
    }
    assert app_calls[0]["bot_name_mapping"]["Bot_4"] == "研究员"
    assert _FakeOrchestrator.last.kwargs["feishu_bot_manager"] is manager
    assert server_instances[0].started is True
    assert server_instances[0].should_exit is True


def test_confirmed_feishu_entrypoint_installs_bounded_shutdown_reapers(monkeypatch):
    script = _load_script()
    monkeypatch.setattr(script, "load_dotenv", lambda: None)
    calls = []
    from agents_debate import engine as orchestrator

    monkeypatch.setattr(orchestrator, "install_signal_reapers", lambda: calls.append("installed"))
    monkeypatch.setattr(script, "run_webhook_only", lambda: calls.append("webhook"))

    assert script.main(["webhook", "--confirm-live"]) == 0
    assert calls == ["installed", "webhook"]
