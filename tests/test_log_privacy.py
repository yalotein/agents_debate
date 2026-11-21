"""Regression tests ensuring private message data never reaches logs."""

import json
import logging
from types import SimpleNamespace

import pytest

from agents_debate import commands
from agents_debate.agents.human_agent import HumanAgent
from agents_debate.core.config import AgentConfig, DebateConfig, FlowControlConfig
from agents_debate.core.state import DebateStage, create_initial_state
from agents_debate.nodes.agent_node import create_agent_node
from agents_debate import orchestrator as orchestrator_module
from agents_debate.providers import feishu_longpoll_client
from agents_debate.providers.feishu_longpoll_client import FeishuLongPollClient
from agents_debate.providers.feishu_provider import FeishuBotProvider, MultiFeishuBotManager


def test_webhook_does_not_log_private_message_or_exception(monkeypatch, capsys):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from agents_debate.server import webhook_server

    marker = "PRIVATE_WEBHOOK_DEBATE_TEXT"
    manager = MultiFeishuBotManager(
        [{"app_id": "cli_private", "app_secret": "secret", "verification_token": "token"}]
    )
    bot = manager.get_bot("bot_0")
    assert bot is not None

    def receive_message(event):
        if event.get("event", {}).get("message", {}).get("message_id") == "private-failure":
            raise RuntimeError("PRIVATE_WEBHOOK_EXCEPTION_TEXT")
        return {
            "content": marker,
            "mentions": [{"user_name": "PRIVATE_PERSON_NAME"}],
            "reply_to": {"parent_content": "PRIVATE_REPLY_CONTEXT"},
            "sender_type": "user",
            "chat_id": "PRIVATE_CHAT_ID",
        }

    bot.receive_message = receive_message
    monkeypatch.setattr(
        webhook_server,
        "get_message_gateway",
        lambda: SimpleNamespace(current_speaker=None, request_interrupt=lambda *_a, **_k: True),
    )
    client = TestClient(webhook_server.create_app(bot_manager=manager, strict_bot_tokens=False))
    response = client.post(
        "/webhook/feishu/bot_0",
        json={
            "token": "token",
            "type": "im.message.receive_v1",
            "event": {"message": {"message_id": "private-id"}},
        },
    )
    assert response.status_code == 200
    failed_response = client.post(
        "/webhook/feishu/bot_0",
        json={
            "token": "token",
            "type": "im.message.receive_v1",
            "event": {"message": {"message_id": "private-failure"}},
        },
    )
    assert failed_response.status_code == 200
    captured = capsys.readouterr()
    output = captured.out + captured.err
    assert marker not in output
    assert "PRIVATE_PERSON_NAME" not in output
    assert "PRIVATE_REPLY_CONTEXT" not in output
    assert "PRIVATE_WEBHOOK_EXCEPTION_TEXT" not in output


def test_provider_parse_failure_does_not_log_raw_content(capsys):
    marker = "PRIVATE_MALFORMED_FEISHU_BODY"
    provider = FeishuBotProvider(app_id="cli_private", app_secret="secret")
    provider.receive_message(
        {
            "type": "im.message.receive_v1",
            "event": {
                "message": {"message_type": "text", "content": marker},
                "sender": {},
                "chat": {},
            },
        }
    )
    assert marker not in capsys.readouterr().out


def test_longpoll_debug_does_not_log_private_content(monkeypatch, caplog):
    marker = "PRIVATE_LONGPOLL_DEBATE_TEXT"
    monkeypatch.setattr(
        feishu_longpoll_client,
        "get_message_gateway",
        lambda: SimpleNamespace(current_speaker=None, request_interrupt=lambda *_a, **_k: True),
    )
    client = FeishuLongPollClient(app_id="cli_private", app_secret="secret")
    raw = json.dumps({"text": marker})
    with caplog.at_level(logging.DEBUG, logger=feishu_longpoll_client.__name__):
        client._handle_message(
            {
                "message_id": "private-message-id",
                "msg_type": "text",
                "body": {"content": raw},
                "sender": {"sender_type": "user", "id": "private-sender"},
                "chat_id": "private-chat",
            }
        )
    assert marker not in caplog.text
    assert raw not in caplog.text
    assert "private-message-id" not in caplog.text
    assert "private-sender" not in caplog.text


def test_resume_command_does_not_log_private_input(monkeypatch, caplog):
    marker = "PRIVATE_RESUME_DEBATE_TEXT"
    monkeypatch.setattr(
        commands,
        "get_message_gateway",
        lambda: SimpleNamespace(
            resume_with_message=lambda *_a, **_k: "resumed",
        ),
    )
    with caplog.at_level(logging.INFO, logger=commands.__name__):
        commands.cmd_resume(marker)
    assert marker not in caplog.text


def test_human_agent_does_not_print_custom_system_prompt(monkeypatch, capsys):
    marker = "PRIVATE_CUSTOM_SYSTEM_PROMPT_CANARY"
    monkeypatch.setattr("builtins.input", lambda _prompt: "skip")
    agent = HumanAgent(name="Human", stance="neutral", role="observer", system_prompt=marker)
    state = create_initial_state(
        "private topic", [{"name": "Human", "stance": "neutral", "role": "observer"}], {}
    )
    state["current_stage"] = DebateStage.OPENING

    agent.generate_response(state)

    output = capsys.readouterr().out
    assert marker not in output
    assert "custom system prompt is configured" in output


def test_unknown_command_does_not_log_command_payload(caplog):
    marker = "/PRIVATE_COMMAND_CANARY"
    with caplog.at_level(logging.WARNING, logger=commands.__name__):
        assert commands.handle_command(marker)
    assert marker not in caplog.text


def test_longpoll_start_does_not_log_feishu_app_id(monkeypatch, caplog):
    marker = "cli_PRIVATE_APP_ID_CANARY"
    manager = feishu_longpoll_client.MultiFeishuLongPollClient(
        [{"app_id": marker, "app_secret": "private-secret"}]
    )

    class FakeThread:
        def __init__(self, **_kwargs):
            pass

        def start(self):
            pass

    monkeypatch.setattr(feishu_longpoll_client.threading, "Thread", FakeThread)
    with caplog.at_level(logging.INFO, logger=feishu_longpoll_client.__name__):
        manager.start_polling_all(chat_id="private-chat")

    assert marker not in caplog.text
    assert "Started one Feishu poll thread" in caplog.text


def test_agent_node_omits_memory_backend_exception_details(capsys):
    marker = "PRIVATE_MEMORY_DSN_AND_CLAIM_CANARY"

    class Agent:
        name = "Bot_1"
        stance = "support"
        role = "analyst"

        def generate_response(self, _state, memory_context=None):
            return (
                "A routine debate claim.",
                [{"type": "paper", "title": "A cited report", "url": ""}],
            )

    class RaisingMemoryClient:
        enabled = True

        def get_debate_memory_summary(self, _topic):
            return ""

        def record_finding(self, **_kwargs):
            raise RuntimeError(marker)

        def record_citation(self, **_kwargs):
            raise RuntimeError(marker)

    state = create_initial_state(
        "transport policy",
        [{"name": "Bot_1", "stance": "support", "role": "analyst"}],
        {},
    )
    create_agent_node(Agent(), memory_client=RaisingMemoryClient())(state)

    output = capsys.readouterr().out
    assert marker not in output
    assert output.count("exception details omitted") == 2


def test_agent_node_does_not_log_post_generation_interrupt_text_or_target(capsys):
    message_marker = "PRIVATE_POST_GENERATION_INTERRUPT_CANARY"
    target_marker = "PRIVATE_AGENT_TARGET_CANARY"

    class Gateway:
        interrupt = None

        def set_current_speaker(self, _name):
            pass

        def wait_if_paused(self):
            return False

        def check_stop(self):
            return False

        def check_interrupt(self):
            return self.interrupt

        def clear_interrupt(self):
            self.interrupt = None

        def get_pending_messages(self, _name):
            return []

        def has_pending_messages(self, _name):
            return False

    gateway = Gateway()

    class Agent:
        name = "Bot_1"
        stance = "support"
        role = "analyst"

        def generate_response(self, _state, memory_context=None):
            gateway.interrupt = {
                "requested": True,
                "message": message_marker,
                "target_agent": target_marker,
            }
            return "A routine debate claim."

    state = create_initial_state(
        "transport policy",
        [{"name": "Bot_1", "stance": "support", "role": "analyst"}],
        {},
    )
    create_agent_node(Agent(), message_gateway=gateway)(state)

    output = capsys.readouterr().out
    assert message_marker not in output
    assert target_marker not in output


@pytest.mark.parametrize("agent_kind", ["feishu", "feishu_provider"])
def test_feishu_interrupt_diagnostic_omits_agent_and_target_names(agent_kind, monkeypatch, capsys):
    from agents_debate.agents.feishu_agent import FeishuDebateAgent, InterruptException
    from agents_debate.agents.feishu_provider_agent import FeishuProviderAgent
    from agents_debate.core.state import DebateStage

    agent_name = "PRIVATE_CONFIGURED_AGENT_NAME"
    target_name = "PRIVATE_MENTION_TARGET_NAME"

    class Gateway:
        def check_interrupt(self):
            return {"requested": True, "target_agent": target_name}

        def clear_interrupt(self):
            pass

        def has_pending_messages(self, _name):
            return False

    class Feishu:
        def send_message(self, **_kwargs):
            pass

    class Provider:
        def call_agent(self, **_kwargs):
            return SimpleNamespace()

    monkeypatch.setattr("agents_debate.core.message_gateway.get_message_gateway", lambda: Gateway())
    if agent_kind == "feishu":
        agent = FeishuDebateAgent(
            name=agent_name,
            feishu_provider=Feishu(),
            chat_id="chat",
            llm_client=SimpleNamespace(generate=lambda **_kwargs: "safe response"),
            post_speech_delay=0,
        )
    else:
        module = __import__("agents_debate.agents.feishu_provider_agent", fromlist=["x"])
        monkeypatch.setattr(module, "create_provider", lambda *_args, **_kwargs: Provider())
        monkeypatch.setattr(
            module,
            "enforce_agent_result_contract",
            lambda *_args, **_kwargs: SimpleNamespace(success=True, result="safe response"),
        )
        agent = FeishuProviderAgent(
            name=agent_name,
            feishu_provider=Feishu(),
            chat_id="chat",
            post_speech_delay=0,
        )

    state = create_initial_state(
        "transport policy",
        [{"name": agent_name, "stance": "support", "role": "analyst"}],
        {},
    )
    state["current_stage"] = DebateStage.OPENING
    with pytest.raises(InterruptException):
        agent.generate_response(state)

    output = capsys.readouterr().out
    assert agent_name not in output
    assert target_name not in output


@pytest.mark.parametrize("agent_kind", ["feishu", "feishu_provider"])
def test_feishu_send_diagnostics_omit_configured_agent_name(agent_kind, monkeypatch, capsys):
    from agents_debate.agents.feishu_agent import FeishuDebateAgent
    from agents_debate.agents.feishu_provider_agent import FeishuProviderAgent
    from agents_debate.core.state import DebateStage

    agent_name = "PRIVATE_CONFIGURED_AGENT_NAME"

    class Feishu:
        def __init__(self):
            self.sent = []

        def send_message(self, **_kwargs):
            self.sent.append(_kwargs)

    class Provider:
        def call_agent(self, **_kwargs):
            return SimpleNamespace()

    monkeypatch.setattr("agents_debate.core.message_gateway.get_message_gateway", lambda: None)
    feishu = Feishu()
    if agent_kind == "feishu":
        agent = FeishuDebateAgent(
            name=agent_name,
            feishu_provider=feishu,
            chat_id="chat",
            llm_client=SimpleNamespace(generate=lambda **_kwargs: "safe response"),
            post_speech_delay=0,
        )
    else:
        module = __import__("agents_debate.agents.feishu_provider_agent", fromlist=["x"])
        monkeypatch.setattr(module, "create_provider", lambda *_args, **_kwargs: Provider())
        monkeypatch.setattr(
            module,
            "enforce_agent_result_contract",
            lambda *_args, **_kwargs: SimpleNamespace(success=True, result="safe response"),
        )
        agent = FeishuProviderAgent(
            name=agent_name,
            feishu_provider=feishu,
            chat_id="chat",
            post_speech_delay=0,
        )

    state = create_initial_state(
        "transport policy",
        [{"name": agent_name, "stance": "support", "role": "analyst"}],
        {},
    )
    state["current_stage"] = DebateStage.OPENING
    agent.generate_response(state)

    assert len(feishu.sent) == 1
    assert agent_name not in capsys.readouterr().out


def test_flow_control_initialization_does_not_log_provider_exception(monkeypatch, capsys):
    marker = "PRIVATE_FLOW_CONTROL_API_KEY_CANARY"

    def fail_client(**_kwargs):
        raise RuntimeError(marker)

    monkeypatch.setattr(orchestrator_module, "create_llm_client", fail_client)
    orchestrator = orchestrator_module.DebateOrchestrator(use_provider_agent=True)
    orchestrator.setup(
        DebateConfig(
            topic="privacy check",
            agents=[AgentConfig(name="Bot_1", stance="support", role="analyst")],
            flow_control=FlowControlConfig(provider="openrouter", api_key=marker),
        ),
        prebuilt_agents={"Bot_1": SimpleNamespace(name="Bot_1")},
    )

    output = capsys.readouterr().out
    assert marker not in output
    assert "exception details omitted" in output


def test_provider_cleanup_does_not_log_exception_details(capsys):
    marker = "PRIVATE_PROVIDER_PATH_CANARY"

    class Provider:
        def cleanup(self):
            raise RuntimeError(marker)

    orchestrator = orchestrator_module.DebateOrchestrator(use_provider_agent=True)
    orchestrator.agents = {"Bot_1": SimpleNamespace(name="Bot_1", provider=Provider())}
    orchestrator.stop_all_providers()

    output = capsys.readouterr().out
    assert marker not in output
    assert "exception details omitted" in output


def test_provider_contract_diagnostic_does_not_log_context_identifier(capsys):
    from agents_debate.providers.base import AgentResult, enforce_agent_result_contract

    marker = "PRIVATE_CONFIGURED_AGENT_NAME"
    invalid_result = AgentResult(success=True, result="", trajectory=[], metadata={})

    enforce_agent_result_contract(invalid_result, context=marker)

    assert marker not in capsys.readouterr().out
